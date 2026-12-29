"""Regression gates for the final audit; all providers stay offline."""
from datetime import UTC, datetime
import io

import pytest
from fastapi import HTTPException
from pydantic import SecretStr
from sqlalchemy import event, select

from app.core.database import SessionLocal, engine
from app.models import AuditLog, Trip
from app.models.costs import TripExpense
from app.models.route_plans import RoutePlan
from app.services import sankhya


def test_trip_lists_do_not_query_each_plan(client, admin_headers, driver_headers):
    point = dict(address='Rua de teste', latitude=-23, longitude=-46)
    with SessionLocal() as db:
        for i in range(11):
            trip = Trip(driver_id=1, vehicle_id=1, km_inicial=1000, status='FINALIZADA')
            db.add(trip); db.flush()
            db.add(RoutePlan(created_by=1, data=dict(name=f'Histórico {i}', trip_id=trip.id)))
            db.add(RoutePlan(created_by=1, status='CONFIRMADO', data=dict(
                name=f'Programada {i}', driver_id=1, vehicle_id=1, origin=point)))
        db.commit()
    statements = []
    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)
    event.listen(engine, 'before_cursor_execute', record)
    try:
        for url, headers, key in [('/api/trips?page_size=100', admin_headers, 'items'),
                                  ('/api/trips/planned', driver_headers, None)]:
            statements.clear()
            response = client.get(url, headers=headers)
            assert response.status_code == 200, response.text
            rows = response.json()[key] if key else response.json()
            assert len(rows) == 11
            print(url, 'queries=', len(statements))
            assert len(statements) <= 9
            if key:
                assert all(row['route_plan']['trip_id'] == row['id'] for row in rows)
            else:
                assert all(row['vehicle_plate'] == 'ABC1D23' for row in rows)
    finally:
        event.remove(engine, 'before_cursor_execute', record)


@pytest.mark.parametrize('url', [
    '/api/costs?end=9999-12-31',
    '/api/operations?start=9999-12-31&end=9999-12-31',
    '/api/route-executions?date_from=9999-12-31&date_to=9999-12-31',
])
def test_maximum_date_is_validation_error(client, admin_headers, url):
    assert client.get(url, headers=admin_headers).status_code == 422


@pytest.mark.parametrize('body', [
    {'status': '1', 'responseBody': {'fieldsMetadata': [], 'rows': 'bad'}},
    {'status': '1', 'responseBody': {'fieldsMetadata': [{'name': 'NUNOTA'}, {'name': 'NUNOTA'}], 'rows': [[1, 2]]}},
])
def test_sankhya_rejects_malformed_rows(monkeypatch, body):
    monkeypatch.setattr(sankhya.settings, 'sankhya_client_id', 'offline')
    monkeypatch.setattr(sankhya.settings, 'sankhya_client_secret', SecretStr('offline'))
    monkeypatch.setattr(sankhya.settings, 'sankhya_token', SecretStr('offline'))
    monkeypatch.setattr(sankhya, '_post', lambda path, *args: {'access_token': 'offline'} if path == '/authenticate' else body)
    with pytest.raises(HTTPException) as error:
        sankhya.query('SELECT offline')
    assert error.value.status_code == 502


def test_sankhya_rejects_oversized_response(monkeypatch):
    monkeypatch.setattr(sankhya, 'urlopen', lambda *a, **k: io.BytesIO(b'{}' + b' ' * 5_000_000))
    with pytest.raises(HTTPException) as error:
        sankhya._post('/offline', b'{}', {})
    assert error.value.status_code == 503


def test_sankhya_invalid_identity_is_provider_error(monkeypatch):
    monkeypatch.setattr(sankhya, 'query', lambda sql: [dict(NUMNOTA=123, CODEMP=1)])
    with pytest.raises(HTTPException) as error:
        sankhya.lookup_invoice('123')
    assert error.value.status_code == 502


def test_expense_and_audit_rollback_together(client, admin_headers, monkeypatch):
    from app.api import costs
    with SessionLocal() as db:
        trip = Trip(driver_id=1, vehicle_id=1, km_inicial=1000, status='FINALIZADA')
        db.add(trip); db.commit(); tid = trip.id
    def fail(*args, **kwargs):
        raise RuntimeError('offline audit storage failure')
    monkeypatch.setattr(costs, 'audit', fail)
    with pytest.raises(RuntimeError, match='offline audit storage failure'):
        client.post(f'/api/costs/trips/{tid}/expenses', headers=admin_headers, json=dict(
            request_key='rollback-offline', category='PEDAGIO', amount='19.99', description='Teste transacional'))
    with SessionLocal() as db:
        assert db.scalar(select(TripExpense.id)) is None
        assert db.scalar(select(AuditLog.id)) is None


def test_costs_load_only_plans_for_selected_trips(client, admin_headers):
    with SessionLocal() as db:
        trip = Trip(driver_id=1, vehicle_id=1, km_inicial=1000, status='FINALIZADA', data_saida=datetime(2026, 12, 29, 12, tzinfo=UTC))
        db.add(trip); db.flush()
        db.add(RoutePlan(created_by=1, data=dict(name='Selecionado', trip_id=trip.id)))
        for i in range(30):
            db.add(RoutePlan(created_by=1, data=dict(name=f'Rascunho {i}', padding='x' * 10000)))
        db.commit(); tid = trip.id
    loaded = []
    def track(session, instance):
        if isinstance(instance, RoutePlan): loaded.append(instance.id)
    from sqlalchemy.orm import Session
    event.listen(Session, 'loaded_as_persistent', track)
    try:
        response = client.get(f'/api/costs?trip_id={tid}', headers=admin_headers)
        assert response.status_code == 200
        assert len(response.json()['trips']) == 1
        assert len(response.json()['routes']) == 31
        print('costs full plans loaded=', len(loaded))
        assert len(loaded) == 1
    finally:
        event.remove(Session, 'loaded_as_persistent', track)


def test_compose_forwards_collector_and_optional_cargo_settings():
    from pathlib import Path
    from app.core.config import Settings
    settings = Settings(_env_file=None, sankhya_weight_field='', sankhya_weight_unit='',
                        sankhya_volume_field='', sankhya_volume_unit='')
    assert settings.sankhya_weight_field is None and settings.sankhya_volume_unit is None
    root = Path(__file__).resolve().parents[2]
    for name in ('docker-compose.yml', 'docker-compose.oracle.yml'):
        source = (root / name).read_text(encoding='utf8')
        for variable in ('TRACKING_SYNC_ENABLED', 'TRACKING_POLL_SECONDS', 'TRACKING_REQUEST_INTERVAL_SECONDS',
                         'TRACKING_STALE_SECONDS', 'TRACKING_RETRY_MAX_SECONDS', 'SANKHYA_TIMEOUT_SECONDS',
                         'SANKHYA_WEIGHT_FIELD', 'SANKHYA_WEIGHT_UNIT', 'SANKHYA_VOLUME_FIELD', 'SANKHYA_VOLUME_UNIT'):
            assert f'{variable}: ${{{variable}:-' in source


def test_driver_cannot_read_or_change_other_trip(client, driver_headers):
    from app.models import Driver, User, Vehicle, TripInvoice
    from app.models.enums import UserRole
    with SessionLocal() as db:
        other = User(nome='Outro', email='other@example.invalid', senha_hash='unused', role=UserRole.MOTORISTA)
        db.add(other); db.flush()
        driver = Driver(nome='Outro', user_id=other.id)
        vehicle = Vehicle(placa='TST4A01', marca='VW', modelo='Teste', tipo='Bau', km_atual=1000)
        db.add_all([driver, vehicle]); db.flush()
        trip = Trip(driver_id=driver.id, vehicle_id=vehicle.id, km_inicial=1000, status='EM_ANDAMENTO')
        db.add(trip); db.flush()
        invoice = TripInvoice(trip_id=trip.id, numero_nota='OTHER', volumes=1)
        db.add(invoice); db.commit(); tid, iid = trip.id, invoice.id
    for method, path, body in [
        ('GET', f'/api/trips/{tid}', None),
        ('GET', f'/api/trips/{tid}/deliveries', None),
        ('GET', f'/api/trips/{tid}/deliveries/{iid}', None),
        ('POST', f'/api/trips/{tid}/deliveries/{iid}/start', None),
        ('POST', f'/api/trips/{tid}/deliveries/{iid}/finish', {}),
        ('POST', f'/api/trips/{tid}/finish', dict(km_final=1100)),
    ]:
        assert client.request(method, path, headers=driver_headers, json=body).status_code == 403


def test_three_modules_share_the_same_trip(client, admin_headers, driver_headers, monkeypatch):
    from app.services import route_planning, tracking
    from test_route_plans import fake_matrix, fake_geometry
    monkeypatch.setattr(route_planning, 'matrix', fake_matrix)
    monkeypatch.setattr(route_planning, 'geometry', fake_geometry)
    monkeypatch.setattr(tracking.provider, 'positions', lambda: pytest.fail('Unexpected Positron call'))
    monkeypatch.setattr(sankhya, 'query', lambda sql: [dict(
        NUMNOTA=123, NUNOTA=456, CODEMP=1, SERIENOTA='A', QTDVOL=2,
        NOMEPARC='Cliente de teste', TIPO='Rua', NOMEEND='Teste', NOMECID='São Paulo')])
    imported = client.post('/api/route-plans/invoice-lookup-batch', headers=admin_headers, json={'numbers':['123']})
    assert imported.status_code == 200
    invoice = imported.json()['invoices'][0]
    assert invoice['external_id'] == '456' and invoice['volumes'] == 2
    origin = dict(address='Rua da origem', latitude=-23.5, longitude=-46.6)
    note = dict(number=invoice['number'], external_id=invoice['external_id'], volumes=invoice['volumes'],
                source='SANKHYA', destination=dict(address=invoice['address'], latitude=-23.6, longitude=-46.7),
                weight_kg=50, volume_m3=1, service_minutes=10)
    assert client.put('/api/vehicles/1', headers=admin_headers, json=dict(max_weight_kg=100, max_volume_m3=2, average_km_l=5)).status_code == 200
    plan = client.post('/api/route-plans', headers=admin_headers, json=dict(
        name='Auditoria integrada', vehicle_id=1, driver_id=1, origin=origin, invoices=[note])).json()
    pid = plan['id']
    calculated = client.post(f'/api/route-plans/{pid}/calculate', headers=admin_headers, json={'revision':0})
    assert calculated.status_code == 200, calculated.text
    assert calculated.json()['result']['planning']['feasible']
    assert client.post(f'/api/route-plans/{pid}/confirm', headers=admin_headers, json={'revision':1}).status_code == 200
    budget = client.put(f'/api/costs/plans/{pid}', headers=admin_headers, json=dict(
        revision=0, plan_revision=2, distance_km='100', fuel_price='6', reason='Distância revisada em teste'))
    assert budget.status_code == 200 and budget.json()['current']['total'] == '120.00'
    response = client.post('/api/trips', headers=driver_headers, json=dict(route_plan_id=pid, vehicle_id=1, km_inicial=1000))
    assert response.status_code == 201, response.text
    tid = response.json()['id']
    items = client.get('/api/checklist-items', headers=driver_headers).json()
    assert client.post(f'/api/trips/{tid}/checklist', headers=driver_headers, json=dict(
        answers=[dict(checklist_item_id=item['id'], status='OK') for item in items])).status_code == 201
    assert client.post(f'/api/trips/{tid}/start', headers=driver_headers).status_code == 200
    invoice_id = client.get(f'/api/trips/{tid}/deliveries', headers=driver_headers).json()[0]['id']
    for action in ('start', 'finish'):
        assert client.post(f'/api/trips/{tid}/deliveries/{invoice_id}/{action}', headers=driver_headers).status_code == 200
    assert client.post(f'/api/trips/{tid}/finish', headers=driver_headers, json=dict(km_final=1100)).status_code == 200
    expense = client.post(f'/api/costs/trips/{tid}/expenses', headers=admin_headers, json=dict(
        request_key='integrated-audit-key', category='COMBUSTIVEL', amount='100.25', description='Consumo medido em teste'))
    assert expense.status_code == 201
    central = client.get('/api/operations', headers=admin_headers).json()
    route = next(r for r in central['routes'] if r['plan_id'] == pid)
    assert route['trip_id'] == tid and route['progress_percent'] == 100
    assert route['status'] == 'FINALIZADA' and route['deliveries']['completed'] == 1
    row = client.get(f'/api/costs?trip_id={tid}', headers=admin_headers).json()['trips'][0]
    assert row['plan_id'] == pid and row['metrics']['planned'] == '120.00'
    assert row['metrics']['actual'] == '100.25' and row['metrics']['difference'] == '-19.75'
    assert row['metrics']['cost_per_km'] == '1.00' and row['metrics']['completed_deliveries'] == 1
    assert client.get(f'/api/costs/plans/{pid}', headers=admin_headers).json()['original'] == budget.json()['original']


def test_weekly_schedule_does_not_query_each_execution(client, admin_headers):
    from datetime import timedelta
    from app.models.route_templates import RouteTemplate, RouteExecution
    with SessionLocal() as db:
        template = RouteTemplate(created_by=1, data=dict(name='Teste', active=True))
        db.add(template); db.flush()
        for i in range(11):
            trip = Trip(driver_id=1, vehicle_id=1, km_inicial=1000, status='FINALIZADA')
            db.add(trip); db.flush()
            plan = RoutePlan(created_by=1, data=dict(name=f'Execução {i}', trip_id=trip.id, template_revision=0))
            db.add(plan); db.flush()
            start = datetime(2026, 12, 29, 12, tzinfo=UTC) + timedelta(minutes=i)
            db.add(RouteExecution(template_id=template.id, plan_id=plan.id, driver_id=1, vehicle_id=1,
                                  starts_at=start, ends_at=start+timedelta(hours=1), request_key=f'audit-execution-{i}', created_by=1))
        db.commit()
    statements = []
    def record(*args): statements.append(1)
    event.listen(engine, 'before_cursor_execute', record)
    try:
        response = client.get('/api/route-executions?date_from=2026-12-29&date_to=2026-12-29', headers=admin_headers)
        assert response.status_code == 200, response.text
        assert len(response.json()) == 11 and all(e['status'] == 'FINALIZADA' for e in response.json())
        print('weekly schedule queries=', len(statements))
        assert len(statements) <= 7
    finally:
        event.remove(engine, 'before_cursor_execute', record)
