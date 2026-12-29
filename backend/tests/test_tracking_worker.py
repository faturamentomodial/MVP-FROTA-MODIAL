from datetime import UTC, datetime, timedelta
import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import pytest
from pydantic import SecretStr
from sqlalchemy import func, select
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.entities import TrackingPositionRecord, VehicleTracking
from app.models.tracking_sync import TrackingSyncState
from app.services import tracking


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(settings,'tracking_sync_enabled',True)
    monkeypatch.setattr(settings,'positron_login','offline-test')
    monkeypatch.setattr(settings,'positron_password',SecretStr('offline-test'))
    monkeypatch.setattr(tracking.random,'uniform',lambda *_:0)
    with SessionLocal() as db:
        db.add(VehicleTracking(vehicle_id=1,tracker_id='123'));db.commit()
    return tracking.TrackingPosition(tracker_id='123',latitude=-23,longitude=-46,recorded_at=datetime.now(UTC))


def test_worker_collects_with_no_interface_or_websocket(configured,monkeypatch):
    monkeypatch.setattr(tracking.provider,'positions',lambda:[configured])
    async def run():
        task=asyncio.create_task(tracking.tracking_worker())
        try:
            for _ in range(100):
                await asyncio.sleep(.01)
                with SessionLocal() as db:
                    if db.scalar(select(func.count()).select_from(TrackingPositionRecord)):
                        return
            pytest.fail('Background collector did not persist GPS without a client')
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):await task
    asyncio.run(run())
    with SessionLocal() as db:assert db.get(TrackingSyncState,'POSITRON').last_success_at


def test_failure_backoff_recovery_preserves_last_valid_position(configured,monkeypatch):
    clock=[datetime.now(UTC)]
    monkeypatch.setattr(tracking,'utcnow',lambda:clock[0])
    monkeypatch.setattr(tracking.provider,'positions',lambda:[configured])
    tracking.collect_once()
    def fail():raise tracking.ProviderUnavailable('Pósitron indisponível',retry_after=120)
    monkeypatch.setattr(tracking.provider,'positions',fail)
    clock[0]+=timedelta(seconds=settings.tracking_poll_seconds)
    with pytest.raises(tracking.ProviderUnavailable):tracking.collect_once()
    with SessionLocal() as db:
        state=db.get(TrackingSyncState,'POSITRON')
        assert state.failures==1 and state.error
        assert tracking.as_utc(state.next_attempt_at)>=clock[0]+timedelta(seconds=120)
        assert db.scalar(select(func.count()).select_from(TrackingPositionRecord))==1
        first_success=state.last_success_at
    with pytest.raises(tracking.ProviderUnavailable):tracking.collect_once()
    clock[0]+=timedelta(seconds=121)
    with pytest.raises(tracking.ProviderUnavailable):tracking.collect_once()
    with SessionLocal() as db:assert db.get(TrackingSyncState,'POSITRON').failures==2
    clock[0]+=timedelta(seconds=121)
    monkeypatch.setattr(tracking.provider,'positions',lambda:[configured])
    tracking.collect_once()
    with SessionLocal() as db:
        state=db.get(TrackingSyncState,'POSITRON')
        assert state.failures==0 and state.error is None and state.last_success_at>first_success
        assert db.scalar(select(func.count()).select_from(TrackingPositionRecord))==1


def test_concurrent_collectors_only_one_provider_call(configured,monkeypatch):
    entered,release=Event(),Event();calls=[]
    def positions():
        calls.append(1);entered.set();assert release.wait(10);return [configured]
    monkeypatch.setattr(tracking.provider,'positions',positions)
    with ThreadPoolExecutor(2) as pool:
        first=pool.submit(tracking.collect_once)
        assert entered.wait(5)
        try:pool.submit(tracking.collect_once).result(timeout=5)
        finally:release.set()
        first.result(timeout=5)
    assert calls==[1]


def test_disabled_collector_preserves_on_demand_without_automatic_history(configured, monkeypatch):
    monkeypatch.setattr(settings, 'tracking_sync_enabled', False)
    calls = []
    monkeypatch.setattr(tracking.provider, 'positions', lambda: calls.append('positions') or [])
    def forbidden_history(*args):
        pytest.fail('Disabled collector must not add automatic history requests')
    monkeypatch.setattr(tracking.provider, 'history', forbidden_history)
    tracking.collect_once()
    assert calls == []
    with SessionLocal() as db:
        tracking.sync_latest(db)
        tracking.sync_latest(db)
    assert calls == ['positions']


def test_duplicate_positions_upsert_is_idempotent_and_emits_realtime(configured):
    from app.services.realtime import RealtimeVersion
    with SessionLocal() as db:
        links={'123':db.get(VehicleTracking,1)}
        before=db.get(RealtimeVersion,'tracking').version
        assert tracking.persist_positions(db,[configured,configured],links)==1
        db.expire_all();version=db.get(RealtimeVersion,'tracking').version
        assert version!=before
        assert tracking.persist_positions(db,[configured],links)==0
        from datetime import timezone
        same_instant = configured.model_copy(update={
            'recorded_at': configured.recorded_at.astimezone(timezone(timedelta(hours=-3)))})
        assert tracking.persist_positions(db,[same_instant],links)==0
        db.expire_all();assert db.get(RealtimeVersion,'tracking').version==version


def test_link_changed_during_remote_call_discards_old_gps(configured,monkeypatch):
    def remote():
        with SessionLocal() as db:
            db.get(VehicleTracking,1).tracker_id='456';db.commit()
        return [configured]
    monkeypatch.setattr(tracking.provider,'positions',remote)
    tracking.collect_once()
    with SessionLocal() as db:assert db.scalar(select(func.count()).select_from(TrackingPositionRecord))==0


def test_future_gps_is_rejected(configured):
    future=configured.model_copy(update={'recorded_at':datetime.now(UTC)+timedelta(days=1)})
    with SessionLocal() as db:
        assert tracking.persist_positions(db,[future],{'123':db.get(VehicleTracking,1)})==0


def test_missing_vehicle_history_budget_is_bounded_and_rotates(configured,monkeypatch):
    from app.models import Vehicle
    with SessionLocal() as db:
        for i in range(2,5):
            vehicle=Vehicle(placa=f'TST{i}A00',marca='VW',modelo='Delivery',tipo='Baú')
            db.add(vehicle);db.flush();db.add(VehicleTracking(vehicle_id=vehicle.id,tracker_id=str(i)))
        db.commit()
    calls=[];clock=[datetime.now(UTC)]
    monkeypatch.setattr(tracking,'utcnow',lambda:clock[0])
    monkeypatch.setattr(tracking.provider,'positions',lambda:[])
    monkeypatch.setattr(tracking.provider,'history',lambda key,*args:calls.append(key) or [])
    for _ in range(4):
        before=len(calls);tracking.collect_once();assert len(calls)==before+1
        clock[0]+=timedelta(seconds=settings.tracking_poll_seconds)
    assert len(set(calls))==4


def test_disabled_collector_never_calls_provider(configured,monkeypatch):
    monkeypatch.setattr(settings,'tracking_sync_enabled',False)
    monkeypatch.setattr(tracking.provider,'positions',lambda:pytest.fail('Disabled worker called provider'))
    tracking.collect_once()


def test_no_links_does_not_claim_successful_provider_sync(configured,monkeypatch):
    with SessionLocal() as db:db.delete(db.get(VehicleTracking,1));db.commit()
    monkeypatch.setattr(tracking.provider,'positions',lambda:pytest.fail('No linked trackers'))
    tracking.collect_once()
    with SessionLocal() as db:assert db.get(TrackingSyncState,'POSITRON').last_success_at is None


def test_request_spacing_is_shared_and_configurable(configured,monkeypatch):
    waits=[];now=datetime.now(UTC)
    monkeypatch.setattr(tracking,'utcnow',lambda:now)
    monkeypatch.setattr(tracking,'sleep',waits.append)
    monkeypatch.setattr(settings,'tracking_request_interval_seconds',2)
    tracking.reserve_request_slot();tracking.reserve_request_slot();tracking.reserve_request_slot()
    assert waits==[0,2,4]


@pytest.mark.parametrize('header,expected',[('180',180),('invalid',None)])
def test_provider_exposes_retry_after_without_revealing_credentials(configured,monkeypatch,header,expected):
    from urllib.error import HTTPError
    p=tracking.PositronTrackingProvider();p._token='test'
    def unavailable(*args):raise HTTPError('https://provider.invalid',429,'rate limit',{'Retry-After':header},None)
    monkeypatch.setattr(p,'_send',unavailable)
    with pytest.raises(tracking.ProviderUnavailable) as exc:p.positions()
    assert exc.value.retry_after==expected
    assert 'offline-test' not in str(exc.value)


def test_lifespan_starts_collector_without_any_request_or_subscriber(configured,monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    ready=Event()
    def remote():ready.set();return [configured]
    monkeypatch.setattr(tracking.provider,'positions',remote)
    with TestClient(app):
        assert ready.wait(5)
        assert not app.state.realtime.subscribers
        # Ensure the short tick has committed before lifespan shutdown.
        for _ in range(100):
            with SessionLocal() as db:
                if db.get(TrackingSyncState,'POSITRON').last_success_at:
                    break
            Event().wait(.01)
        else:pytest.fail('Lifespan collector did not commit')
    with SessionLocal() as db:assert db.scalar(select(func.count()).select_from(TrackingPositionRecord))==1


def test_rate_limit_from_manual_request_defers_other_process_requests(configured,monkeypatch):
    from urllib.error import HTTPError
    p=tracking.PositronTrackingProvider();p._token='test'
    def unavailable(*args):raise HTTPError('https://provider.invalid',429,'rate limit',{'Retry-After':'180'},None)
    monkeypatch.setattr(p,'_send',unavailable)
    now=datetime.now(UTC)
    monkeypatch.setattr(tracking,'utcnow',lambda:now)
    with pytest.raises(tracking.ProviderUnavailable):p.positions()
    waits=[];monkeypatch.setattr(tracking,'sleep',waits.append)
    tracking.reserve_request_slot()
    assert waits==[180]
