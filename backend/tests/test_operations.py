from datetime import UTC, datetime, timedelta
import pytest
from sqlalchemy import event, select
from app.core.database import SessionLocal, engine
from app.models import Checklist, Occurrence, Trip, TripInvoice, Vehicle
from app.models.entities import TrackingPositionRecord, VehicleTracking
from app.models.enums import ChecklistStatus, DeliveryStatus, OccurrenceStatus, OccurrenceType, TripStatus
from app.models.route_plans import RoutePlan
from app.models.route_templates import RouteExecution, RouteTemplate
from app.services.operations import snapshot
from app.services.tracking import utcnow


def seed_operation():
    now = utcnow()
    with SessionLocal() as db:
        trip = Trip(driver_id=1, vehicle_id=1, km_inicial=1000, status=TripStatus.EM_ANDAMENTO, data_saida=now)
        db.add(trip);db.flush()
        invoices = [TripInvoice(trip_id=trip.id, numero_nota=str(i), volumes=1, position=i,
            status=status, pickup_volume=2 if i==1 else None) for i,status in enumerate([
            DeliveryStatus.ENTREGUE, DeliveryStatus.NAO_ENTREGUE, DeliveryStatus.PENDENTE, DeliveryStatus.PENDENTE],1)]
        db.add_all(invoices);db.flush()
        plan = RoutePlan(status='CONFIRMADO', created_by=1, data={'name':'Rota operacional', 'trip_id':trip.id,
            'driver_id':1, 'vehicle_id':1, 'invoices':[{'number':str(i), 'destination':{'address':f'Rua {i}',
            'pickup_volume':3 if i==4 else None}} for i in range(1,5)]})
        db.add_all([plan, Checklist(trip_id=trip.id, driver_id=1, vehicle_id=1, status=ChecklistStatus.COM_PROBLEMAS),
            Occurrence(trip_id=trip.id, driver_id=1, vehicle_id=1, invoice_id=invoices[1].id,
            tipo=OccurrenceType.PROBLEMA_ENTREGA, descricao='Entrega não realizada'),
            Occurrence(trip_id=trip.id, driver_id=1, vehicle_id=1, tipo=OccurrenceType.ATRASO, descricao='Atraso informado'),
            VehicleTracking(vehicle_id=1,tracker_id='123'),
            TrackingPositionRecord(vehicle_id=1, latitude=-23, longitude=-46, recorded_at=now-timedelta(minutes=15))])
        db.commit()
        return trip.id, plan.id


def projection(**kwargs):
    now=utcnow()
    with SessionLocal() as db:
        return snapshot(db, now-timedelta(days=1), now+timedelta(days=1), **kwargs)


def test_operations_progress_stops_and_collection_counts():
    trip_id,plan_id=seed_operation()
    data=projection()
    route=data['routes'][0]
    assert route['id']==f'plano-{plan_id}' and route['trip_id']==trip_id
    assert (route['progress_percent'],route['completed'],route['failed'],route['pending'])==(50,1,1,2)
    assert [s['address'] for s in route['next_stops']]==['Rua 3','Rua 4']
    assert route['pickups']==dict(pending=1,completed=1)
    assert route['deliveries']==dict(pending=1,completed=0)
    assert data['indicators']['drivers_active']==1


def test_operations_stale_gps_is_not_query_time():
    seed_operation()
    data=projection()
    v=data['vehicles'][0]
    assert v['status']=='SEM_COMUNICACAO'
    assert data['generated_at']-v['position']['recorded_at']>=timedelta(minutes=15)
    assert data['integration']['last_success_at'] is None
    assert sum(a['id']=='gps-1' for a in data['alerts'])==1


def test_operations_alerts_unique_and_linked_to_origin():
    seed_operation()
    data=projection()
    alerts=data['alerts']
    assert len(alerts)==len({a['id'] for a in alerts})
    delivery=next(a for a in alerts if a['category']=='ENTREGA_NAO_REALIZADA')
    assert delivery['href'].startswith('/admin/ocorrencias?occurrence=')
    assert sum(a['category']=='OCORRENCIA' for a in alerts)==1
    assert any(a['category']=='CHECKLIST' for a in alerts)
    assert any(a['category']=='INTEGRACAO' for a in alerts)
    assert not any(a['category']=='ATRASO' for a in alerts)  # no schedule = no invented delay


def test_resolved_delivery_occurrence_clears_alert_and_reopening_restores_it(client, admin_headers):
    seed_operation()
    with SessionLocal() as db:
        occurrence = db.scalar(select(Occurrence).where(Occurrence.invoice_id.is_not(None)))
        occurrence_id, invoice_id = occurrence.id, occurrence.invoice_id
    url = f'/api/occurrences/{occurrence_id}'
    assert client.patch(url, headers=admin_headers, json={'status': 'RESOLVIDA'}).status_code == 200
    data = projection()
    assert not any(a['id'] == f'entrega-{invoice_id}' for a in data['alerts'])
    assert any(a['category'] == 'OCORRENCIA' for a in data['alerts'])
    route = data['routes'][0]
    assert (route['completed'], route['failed'], route['pending']) == (1, 1, 2)
    with SessionLocal() as db:
        assert db.get(TripInvoice, invoice_id).status == DeliveryStatus.NAO_ENTREGUE
    assert client.patch(url, headers=admin_headers, json={'status': 'EM_ANALISE'}).status_code == 200
    delivery = next(a for a in projection()['alerts'] if a['id'] == f'entrega-{invoice_id}')
    assert delivery['href'] == f'/admin/ocorrencias?occurrence={occurrence_id}'


def test_unlinked_resolved_occurrence_does_not_clear_delivery_alert():
    seed_operation()
    with SessionLocal() as db:
        linked = db.scalar(select(Occurrence).where(Occurrence.invoice_id.is_not(None)))
        invoice_id = linked.invoice_id
        db.delete(linked)
        db.add(Occurrence(trip_id=linked.trip_id, driver_id=1, vehicle_id=1,
            tipo=OccurrenceType.PROBLEMA_ENTREGA, descricao='Outra ocorrência resolvida',
            status=OccurrenceStatus.RESOLVIDA))
        db.commit()
    assert any(a['id'] == f'entrega-{invoice_id}' for a in projection()['alerts'])


def test_operations_missing_estimates_are_explicit():
    seed_operation()
    route=projection()['routes'][0]
    assert route['arrival_at'] is None and route['return_at'] is None
    assert route['estimate_reason']


def test_operations_empty_route_has_unknown_progress():
    with SessionLocal() as db:
        db.add(RoutePlan(status='CONFIRMADO',created_by=1,data={'name':'Sem paradas','vehicle_id':1,'driver_id':1}))
        db.commit()
    route=projection()['routes'][0]
    assert route['total']==0 and route['progress_percent'] is None
    assert route['delay_minutes'] is None


def test_operations_schedule_and_verifiable_departure_delay():
    now=utcnow()
    with SessionLocal() as db:
        template=RouteTemplate(created_by=1,data={'name':'Rota'})
        plan=RoutePlan(created_by=1,status='CONFIRMADO',data={'name':'Programada','driver_id':1,'vehicle_id':1})
        db.add_all([template,plan]);db.flush()
        db.add(RouteExecution(template_id=template.id,plan_id=plan.id,driver_id=1,vehicle_id=1,
            starts_at=now-timedelta(minutes=20),ends_at=now+timedelta(hours=1), departure_time='10:00',
            request_key='schedule',created_by=1))
        db.commit()
    data=projection(now=now)
    assert data['routes'][0]['status']=='PROGRAMADA'
    assert data['routes'][0]['delay_minutes']==20
    assert any(a['category']=='ATRASO' for a in data['alerts'])
    with SessionLocal() as db:
        db.query(RouteExecution).update({'departure_time':None});db.commit()
    assert projection(now=now)['routes'][0]['delay_minutes'] is None


def test_operations_vehicle_without_link_has_no_fake_position_or_gps_alert():
    data=projection()
    assert data['vehicles'][0]['position'] is None
    assert data['vehicles'][0]['status']=='SEM_VINCULO'
    assert not any(a['category']=='SEM_COMUNICACAO' for a in data['alerts'])


def test_operations_filters_apply_to_routes_fleet_alerts():
    _,pid=seed_operation()
    assert len(projection(route_id=f'plano-{pid}')['routes'])==1
    assert not projection(vehicle_id=999)['routes']
    assert not projection(vehicle_id=999)['vehicles']
    assert not projection(driver_id=999)['routes']
    assert not projection(status='FINALIZADA')['routes']


def test_operations_permissions(client,admin_headers,master_headers,driver_headers):
    from app.core.security import get_password_hash
    from app.models import User
    from app.models.enums import UserRole
    from tests.conftest import login
    with SessionLocal() as db:
        db.add(User(nome='Compras',email='purchases@example.com',senha_hash=get_password_hash('Purchases@123'),role=UserRole.COMPRAS));db.commit()
    assert client.get('/api/operations').status_code==401
    assert client.get('/api/operations',headers=driver_headers).status_code==403
    assert client.get('/api/operations',headers=login(client,'purchases@example.com','Purchases@123')).status_code==403
    assert client.get('/api/operations',headers=admin_headers).status_code==200
    assert client.get('/api/operations',headers=master_headers).status_code==200


@pytest.mark.parametrize('query',['start=2026-12-31&end=2026-12-01','start=2026-01-01&end=2026-12-31','status=FAKE','route_id=invalid','vehicle_id=-1'])
def test_operations_invalid_filters(client,admin_headers,query):
    assert client.get('/api/operations?'+query,headers=admin_headers).status_code==422


def test_operations_period_excludes_old_finished_but_can_include_active():
    now=utcnow()
    with SessionLocal() as db:
        db.add(Trip(driver_id=1,vehicle_id=1,km_inicial=1000,status=TripStatus.EM_ANDAMENTO,data_saida=now-timedelta(days=5)))
        db.commit()
    with SessionLocal() as db:
        assert not snapshot(db,now-timedelta(days=1),now+timedelta(days=1))['routes']
        assert len(snapshot(db,now-timedelta(days=1),now+timedelta(days=1),include_active=True)['routes'])==1


def test_operations_queries_are_bounded_independently_of_route_count():
    seed_operation()
    statements=[]
    def record(*args):statements.append(args[2])
    event.listen(engine,'before_cursor_execute',record)
    try:
        projection();small=len(statements);statements.clear()
        with SessionLocal() as db:
            for i in range(100):
                trip=Trip(driver_id=1,vehicle_id=1,km_inicial=1000,status=TripStatus.FINALIZADA)
                db.add(trip);db.flush()
                db.add(TripInvoice(trip_id=trip.id,numero_nota=f'NF-{i}',volumes=1))
            db.commit()
        statements.clear();projection();large=len(statements)
        assert small==large and large<=14, (small,large)
    finally:event.remove(engine,'before_cursor_execute',record)


def test_operations_operational_situation_filters():
    seed_operation()
    assert len(projection(situation='SEM_COMUNICACAO')['vehicles'])==1
    assert len(projection(situation='SEM_COMUNICACAO')['routes'])==1
    assert not projection(situation='INATIVO')['vehicles']
    assert not projection(situation='INATIVO')['routes']


def test_operations_period_respects_sao_paulo_midnight_on_sqlite():
    from app.services.route_scheduling import LOCAL
    # 01:00 UTC on Dec 28 is still Dec 27 in Sao Paulo.
    with SessionLocal() as db:
        db.add(Trip(driver_id=1, vehicle_id=1, km_inicial=1000,
                    status=TripStatus.FINALIZADA, data_saida=datetime(2026, 12, 28, 1, tzinfo=UTC)))
        db.commit()
    with SessionLocal() as db:
        assert not snapshot(db, datetime(2026, 12, 28, tzinfo=LOCAL),
                            datetime(2026, 12, 29, tzinfo=LOCAL))['routes']
        assert len(snapshot(db, datetime(2026, 12, 27, tzinfo=LOCAL),
                            datetime(2026, 12, 28, tzinfo=LOCAL))['routes']) == 1


def test_operations_cross_midnight_execution_keeps_real_trip_status_without_false_delay():
    now = utcnow()
    with SessionLocal() as db:
        trip = Trip(driver_id=1, vehicle_id=1, km_inicial=1000,
                    status=TripStatus.EM_ANDAMENTO, data_saida=now-timedelta(days=1))
        template = RouteTemplate(created_by=1, data={'name': 'Long route'})
        db.add_all([trip, template]); db.flush()
        plan = RoutePlan(created_by=1, status='CONFIRMADO', data={
            'trip_id': trip.id, 'driver_id': 1, 'vehicle_id': 1})
        db.add(plan); db.flush()
        db.add(RouteExecution(template_id=template.id, plan_id=plan.id, driver_id=1, vehicle_id=1,
            starts_at=now-timedelta(days=1), ends_at=now+timedelta(hours=1),
            departure_time='10:00', request_key='cross-midnight', created_by=1))
        db.add(Checklist(trip_id=trip.id, driver_id=1, vehicle_id=1, status=ChecklistStatus.COM_PROBLEMAS))
        db.commit()
    with SessionLocal() as db:
        data = snapshot(db, now-timedelta(hours=1), now+timedelta(days=1), now=now)
        assert len(data['routes']) == 1
        assert data['routes'][0]['trip_id'] is not None
        assert data['routes'][0]['status'] == 'EM_ANDAMENTO'
        assert data['routes'][0]['delay_minutes'] is None
        assert not any(a['category'] == 'ATRASO' for a in data['alerts'])
        assert any(a['category'] == 'CHECKLIST' for a in data['alerts'])
