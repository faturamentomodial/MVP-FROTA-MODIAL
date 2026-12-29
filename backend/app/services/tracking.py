"""Read-only Positron Sync integration (OpenAPI 1.0.10)."""
from abc import ABC, abstractmethod
from datetime import UTC, datetime, timedelta
import json
from threading import RLock
from time import sleep
from contextlib import contextmanager
import asyncio
import logging
import random
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field, AwareDatetime
from app.core.config import settings


class TrackingPosition(BaseModel):
    tracker_id: str = Field(min_length=1, max_length=120)
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    recorded_at: AwareDatetime
    speed: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    address: str | None = None


class ProviderNotConfigured(RuntimeError):
    pass


class ProviderUnavailable(RuntimeError):
    def __init__(self, message, retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after



class TrackingProvider(ABC):
    @abstractmethod
    def positions(self) -> list[TrackingPosition]:
        """Fetch real positions using the provider's documented contract."""

    @abstractmethod
    def history(self, tracker_id: str, start: datetime, end: datetime) -> list[TrackingPosition]:
        """Fetch real historical positions."""


class PositronTrackingProvider(TrackingProvider):
    base_url = "https://webservices.positronrt.com.br/srb-external-ws"

    def __init__(self):
        self._token = None
        self._lock = RLock()

    @property
    def configured(self):
        return bool(settings.positron_login and settings.positron_password.get_secret_value())

    def _send(self, path, body=None, token=None):
        reserve_request_slot()
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(body).encode()
        with urlopen(Request(self.base_url + path, data=data, headers=headers), timeout=15) as response:
            return json.load(response)

    def _request(self, path, body=None):
        if not self.configured:
            raise ProviderNotConfigured("Configure as credenciais próprias da integração Pósitron no backend.")
        with self._lock:
            try:
                for attempt in range(2):
                    if self._token is None:
                        self._token = self._send("/api/v1/auth/token", {
                            "login": settings.positron_login,
                            "password": settings.positron_password.get_secret_value(),
                        })["token"]
                    try:
                        return self._send(path, body, self._token)
                    except HTTPError as exc:
                        if exc.code != 401 or attempt:
                            raise
                        self._token = None
            except (URLError, TimeoutError, OSError, ValueError, KeyError, TypeError) as exc:
                retry_after = None
                if isinstance(exc, HTTPError) and exc.code in (429, 503):
                    from email.utils import parsedate_to_datetime
                    raw = (exc.headers or {}).get('Retry-After', '')
                    try:
                        retry_after = max(0, float(raw))
                    except ValueError:
                        try:
                            retry_after = max(0, (parsedate_to_datetime(raw) - utcnow()).total_seconds())
                        except (ValueError, TypeError):
                            pass
                    defer_requests(retry_after or settings.tracking_poll_seconds)
                raise ProviderUnavailable("Não foi possível consultar a Pósitron. Verifique as credenciais e a disponibilidade do serviço.", retry_after=retry_after) from exc

    @staticmethod
    def _normalize(rows):
        positions = []
        try:
            if not isinstance(rows, list):
                raise ValueError("Expected list")
            for row in rows:
                if row.get("gps") is False or row.get("estimated") is True:
                    continue
                # API dates without an offset use UTC, per the provider contract.
                date = datetime.fromisoformat(row["moduleDatetime"].replace("Z", "+00:00"))
                positions.append(TrackingPosition(
                    tracker_id=str(row["idVehicle"]), latitude=row["latitude"],
                    longitude=row["longitude"], recorded_at=date.replace(tzinfo=UTC) if date.tzinfo is None else date,
                    speed=row.get("speed"), address=row.get("relationalAddress"),
                ))
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ProviderUnavailable("A Pósitron retornou posições em formato inválido.") from exc
        return positions

    def positions(self) -> list[TrackingPosition]:
        return self._normalize(self._request("/api/v1/position/latest?withAddress=true"))

    def vehicles(self):
        return self._request("/api/v1/vehicle/list")

    def history(self, tracker_id: str, start: datetime, end: datetime) -> list[TrackingPosition]:
        return self._normalize(self._request("/api/v1/position/history", {
            # The live API rejects fractional seconds with HTTP 400.
            "idVehicle": int(tracker_id), "start": start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end": end.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "withDetailedAddress": True,
        }))


provider = PositronTrackingProvider()
sync_lock = RLock()
logger = logging.getLogger(__name__)


def utcnow():
    return datetime.now(UTC)


def as_utc(value):
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def ensure_state(db):
    from app.models.tracking_sync import TrackingSyncState
    if db.bind.dialect.name == 'postgresql':
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    db.connection().execute(insert(TrackingSyncState).values(provider='POSITRON', failures=0, history_cursor=0)
               .on_conflict_do_nothing(index_elements=['provider']))
    db.commit()
    return db.get(TrackingSyncState, 'POSITRON', populate_existing=True)


@contextmanager
def integration_guard(db):
    """Session advisory lock on PostgreSQL; OS lock for local SQLite installations.

    A dedicated connection owns the advisory lock through commits in the work
    session. Process termination releases both kinds of lock automatically.
    """
    from sqlalchemy import text
    if not sync_lock.acquire(blocking=False):
        yield False
        return
    connection = handle = None
    acquired = False
    try:
        if db.bind.dialect.name == 'postgresql':
            connection = db.bind.connect()
            acquired = bool(connection.scalar(text('SELECT pg_try_advisory_lock(780126024)')))
        else:
            import os
            from pathlib import Path
            path = Path(db.bind.url.database or 'tracking').resolve().with_suffix('.tracking.lock')
            handle = open(path, 'a+b')
            if handle.tell() == 0:
                handle.write(b'0'); handle.flush()
            handle.seek(0)
            try:
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                acquired = True
            except OSError:
                pass
        yield acquired
    finally:
        if connection is not None:
            if acquired:
                connection.execute(text('SELECT pg_advisory_unlock(780126024)'))
                connection.commit()
            connection.close()
        if handle is not None:
            handle.close()
        sync_lock.release()


def lock_request_state(db):
    from app.models.tracking_sync import TrackingSyncState
    from sqlalchemy import select, update
    ensure_state(db)
    # Acquire a write lock also on SQLite, before reading the shared budget.
    db.execute(update(TrackingSyncState).where(TrackingSyncState.provider == 'POSITRON')
               .values(failures=TrackingSyncState.failures))
    return db.scalar(select(TrackingSyncState).where(TrackingSyncState.provider == 'POSITRON')
                     .with_for_update().execution_options(populate_existing=True))


def defer_requests(delay):
    """A 429/503 from history or vehicle listing also pauses the shared budget."""
    from app.core.database import SessionLocal
    with SessionLocal() as db:
        state = lock_request_state(db)
        until = utcnow() + timedelta(seconds=delay)
        state.next_request_at = max(until, as_utc(state.next_request_at)) if state.next_request_at else until
        db.commit()


def reserve_request_slot():
    """Reserve a shared minimum spacing for every HTTP call, including auth/retry."""
    from app.core.database import SessionLocal
    with SessionLocal() as db:
        state = lock_request_state(db)
        now = utcnow()
        slot = max(now, as_utc(state.next_request_at)) if state.next_request_at else now
        state.next_request_at = slot + timedelta(seconds=settings.tracking_request_interval_seconds)
        db.commit()
    sleep(max(0, (slot - utcnow()).total_seconds()))


def position_quality(link, position, now):
    if not link:
        return 'SEM_VINCULO'
    if not link.active:
        return 'INATIVO'
    if not position:
        return 'AGUARDANDO_POSICAO'
    if now - as_utc(position.recorded_at) > timedelta(seconds=settings.tracking_stale_seconds):
        return 'SEM_COMUNICACAO'
    return 'ATUALIZADA'


def persist_positions(db, positions, links):
    from sqlalchemy import select
    from app.models.entities import TrackingPositionRecord, VehicleTracking
    from app.services.realtime import bump_versions
    if db.bind.dialect.name == 'postgresql':
        from sqlalchemy.dialects.postgresql import insert
    else:
        from sqlalchemy.dialects.sqlite import insert
    # Revalidate links under row locks: a reassignment during a remote call must
    # never attach the old tracker's GPS to the new physical vehicle.
    active = {link.tracker_id: link for link in db.scalars(select(VehicleTracking).where(
        VehicleTracking.active.is_(True)).with_for_update().execution_options(populate_existing=True))}
    rows = {}
    for position in positions:
        link = active.get(position.tracker_id)
        requested = links.get(position.tracker_id)
        if link is None or requested is None or link.vehicle_id != requested.vehicle_id:
            continue
        if position.recorded_at > utcnow() + timedelta(minutes=5):
            continue
        data = position.model_dump(exclude={'tracker_id'})
        data['recorded_at'] = as_utc(position.recorded_at)
        rows[(link.vehicle_id, data['recorded_at'])] = dict(vehicle_id=link.vehicle_id, **data)
    count = 0
    values = list(rows.values())
    for offset in range(0, len(values), 100):
        statement = insert(TrackingPositionRecord).values(values[offset:offset+100]).on_conflict_do_nothing(
            index_elements=['vehicle_id', 'recorded_at']).returning(TrackingPositionRecord.id)
        count += len(db.connection().execute(statement).all())
    if count:
        bump_versions(db.connection(), {'tracking'})
    db.commit()
    return count


def sync_latest(db):
    """One bounded tick, shared by the lifespan collector and the existing API."""
    from sqlalchemy import select
    from app.models.entities import VehicleTracking
    if not provider.configured:
        return
    with integration_guard(db) as acquired:
        if not acquired:
            return
        state = ensure_state(db)
        now = utcnow()
        if state.next_attempt_at and as_utc(state.next_attempt_at) > now:
            if state.error:
                raise ProviderUnavailable(state.error)
            return
        try:
            links = {link.tracker_id: link for link in db.scalars(select(VehicleTracking)
                     .where(VehicleTracking.active.is_(True)))}
            db.commit()
            if not links:
                return
            state.last_attempt_at = now
            db.commit()
            positions = provider.positions()
            persist_positions(db, positions, links)
            received = {position.tracker_id for position in positions}
            # At most one history request per tick; rotate so a missing
            # vehicle cannot starve the others or burst the provider's API.
            missing = sorted(key for key in links.keys() - received if key.isdecimal())
            if missing and settings.tracking_sync_enabled:
                key = missing[state.history_cursor % len(missing)]
                state.history_cursor += 1
                end = utcnow()
                persist_positions(db, provider.history(key, end - timedelta(hours=24), end),
                                  {key: links[key]})
            state.last_success_at = utcnow()
            state.failures = 0
            state.error = None
            state.next_attempt_at = utcnow() + timedelta(seconds=settings.tracking_poll_seconds)
            db.commit()
        except (ProviderNotConfigured, ProviderUnavailable) as exc:
            db.rollback()
            state = ensure_state(db)
            state.failures += 1
            state.error = str(exc)[:500]
            delay = min(settings.tracking_retry_max_seconds,
                        settings.tracking_poll_seconds * 2 ** min(state.failures - 1, 16))
            delay = max(delay + random.uniform(0, delay * .1), getattr(exc, 'retry_after', None) or 0)
            state.next_attempt_at = utcnow() + timedelta(seconds=delay)
            db.commit()
            raise


def collect_once():
    from app.core.database import SessionLocal
    if settings.tracking_sync_enabled and provider.configured:
        with SessionLocal() as db:
            sync_latest(db)


async def tracking_worker():
    while True:
        try:
            await asyncio.to_thread(collect_once)
        except (ProviderNotConfigured, ProviderUnavailable):
            logger.warning('Tracking unavailable; shared backoff scheduled')
        except Exception:
            logger.exception('Tracking tick failed; retrying on the next tick')
        await asyncio.sleep(5)
