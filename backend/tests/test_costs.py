from decimal import Decimal
from types import SimpleNamespace
import pytest
from sqlalchemy import select
from app.core.database import SessionLocal
from app.models import AuditLog, Trip, TripInvoice, Vehicle, User
from app.models.enums import UserRole
from app.models.route_plans import RoutePlan
from app.services import costs


@pytest.fixture
def assignment():
    with SessionLocal() as db:
        vehicle=db.get(Vehicle,1);vehicle.average_km_l=5
        trip=Trip(driver_id=1,vehicle_id=1,km_inicial=1000,km_final=1100,km_percorrido=100,status='FINALIZADA')
        db.add(trip);db.flush()
        db.add(TripInvoice(trip_id=trip.id,numero_nota='100',volumes=1,status='ENTREGUE'))
        plan=RoutePlan(created_by=1,data=dict(name='Rota custo',vehicle_id=1,driver_id=1,trip_id=trip.id,result={'distance':100000}))
        db.add(plan);db.commit()
        return plan.id,trip.id


def budget_body(**kw):
    return dict(revision=0,plan_revision=0,fuel_price='6.1234',tolls='10.25',overtime_hours='2.5',hourly_rate='12.11',helpers=2,helper_rate='20.20',parking='3.33',other='1.01',reason='Orçamento inicial',**kw)


def expense_body(**kw):
    return dict(request_key='unique-key-123',category='PEDAGIO',amount='10.25',description='Pedágio comprovado',**kw)


def test_budget_precision_defaults_and_history(client,admin_headers,assignment):
    pid,tid=assignment
    result=client.put(f'/api/costs/plans/{pid}',headers=admin_headers,json=budget_body())
    assert result.status_code==200,result.text
    original=result.json()['original']
    assert original['inputs']['distance_km']=='100'
    assert original['inputs']['average_km_l']=='5.0'
    assert original['categories']['COMBUSTIVEL']=='122.47'
    assert original['categories']['HORAS_EXTRAS']=='30.28'
    assert original['total']=='207.74'
    with SessionLocal() as db:
        db.get(Vehicle,1).average_km_l=99;db.commit()
    assert client.get(f'/api/costs/plans/{pid}',headers=admin_headers).json()['current']==original
    body=budget_body();body.update(revision=1,fuel_price='7',reason='Ajuste autorizado')
    updated=client.put(f'/api/costs/plans/{pid}',headers=admin_headers,json=body).json()
    assert updated['original']==original
    assert updated['current']['total']!=original['total']
    assert updated['revision']==2
    assert client.put(f'/api/costs/plans/{pid}',headers=admin_headers,json=body).status_code==409
    with SessionLocal() as db:
        assert len(list(db.scalars(select(AuditLog).where(AuditLog.entidade=='cost_budget'))))==2
    assert len(client.get(f'/api/costs/plans/{pid}/audit',headers=admin_headers).json())==2


@pytest.mark.parametrize('km,consumption,price',[(None,None,None),('0','0','0'),('100',None,'6'),(None,'5','6')])
def test_unknown_and_zero(km,consumption,price):
    inputs=dict(distance_km=km,average_km_l=consumption,fuel_price=price,tolls='0',overtime_hours='0',hourly_rate='0',helpers=0,helper_rate='0',parking='0',other='0')
    result=costs.budget(inputs)
    assert result['total'] is None
    assert result['known_total']=='0.00'
    metrics=costs.comparison(result,[],0,0)
    assert all(metrics[k] is None for k in ('actual','difference','cost_per_km','cost_per_delivery','variation_percent'))


def test_expense_lifecycle_duplicates_concurrency_and_audit(client,admin_headers,assignment):
    pid,tid=assignment;url=f'/api/costs/trips/{tid}/expenses';body=expense_body(receipt='arquivo/recibo-1.pdf')
    response=client.post(url,headers=admin_headers,json=body)
    assert response.status_code==201,response.text
    row=response.json();assert row['created_by']==1 and row['created_at'] and row['amount']=='10.25'
    assert client.post(url,headers=admin_headers,json=body).status_code==409
    edit=f"/api/costs/expenses/{row['id']}"
    body.update(amount='20.99',revision=0)
    assert client.put(edit,headers=admin_headers,json=body).json()['revision']==1
    assert client.put(edit,headers=admin_headers,json=body).status_code==409
    assert client.delete(edit+'?revision=0',headers=admin_headers).status_code==409
    assert client.delete(edit+'?revision=1',headers=admin_headers).status_code==200
    assert client.put(edit,headers=admin_headers,json={**body,'revision':2}).status_code==409
    assert client.post(url,headers=admin_headers,json=body).status_code==409
    overview=client.get('/api/costs',headers=admin_headers).json()
    assert overview['indicators']['actual'] is None
    history=client.get(f'/api/costs/trips/{tid}/audit',headers=admin_headers).json()
    assert [h['action'] for h in history]==['EXPENSE_CREATE','EXPENSE_UPDATE','EXPENSE_DELETE']
    assert history[1]['details']['before']['amount']=='10.25'


def test_comparison_fuel_criterion_and_filters(client,admin_headers,assignment):
    pid,tid=assignment
    assert client.put(f'/api/costs/plans/{pid}',headers=admin_headers,json=budget_body()).status_code==200
    for key,category,amount in [('fuel-key','COMBUSTIVEL','100.00'),('toll-key','PEDAGIO','10.00'),('refill-key','ABASTECIMENTO','500.00')]:
        body=expense_body();body.update(request_key=key,category=category,amount=amount)
        assert client.post(f'/api/costs/trips/{tid}/expenses',headers=admin_headers,json=body).status_code==201
    result=client.get('/api/costs',headers=admin_headers).json()
    m=result['trips'][0]['metrics']
    assert m['actual']=='110.00' and m['refueling']=='500.00'
    assert m['difference']=='-97.74' and m['variation_percent']=='-47.05'
    assert m['cost_per_km']=='1.10' and m['cost_per_delivery']=='110.00'
    assert result['indicators']['actual']=='110.00'
    for filters in [f'plan_id={pid}','vehicle_id=1','driver_id=1',f'trip_id={tid}','start=2000-01-01&end=2099-01-01']:
        assert len(client.get('/api/costs?'+filters,headers=admin_headers).json()['trips'])==1
    for filters in ['vehicle_id=999','driver_id=999','plan_id=999','start=2000-01-01&end=2000-01-02']:
        assert client.get('/api/costs?'+filters,headers=admin_headers).json()['trips']==[]
    filtered=client.get('/api/costs?category=PEDAGIO',headers=admin_headers).json()
    assert filtered['indicators']['actual']=='10.00' and filtered['indicators']['planned']=='10.25'
    assert client.get('/api/costs?start=2026-02-01&end=2026-01-01',headers=admin_headers).status_code==422


@pytest.mark.parametrize('amount',['-0.01','NaN','Infinity','1.001','1000000000'])
def test_invalid_amounts(client,admin_headers,assignment,amount):
    body=expense_body();body['amount']=amount
    assert client.post(f'/api/costs/trips/{assignment[1]}/expenses',headers=admin_headers,json=body).status_code==422


def test_permissions_all_financial_routes(client,driver_headers,assignment):
    pid,tid=assignment
    urls=[('GET','/api/costs',None),('GET',f'/api/costs/plans/{pid}',None),('PUT',f'/api/costs/plans/{pid}',budget_body()),
          ('POST',f'/api/costs/trips/{tid}/expenses',expense_body()),('PUT','/api/costs/expenses/1',expense_body()),
          ('DELETE','/api/costs/expenses/1?revision=0',None),('GET',f'/api/costs/trips/{tid}/audit',None),
          ('GET',f'/api/costs/plans/{pid}/audit',None)]
    for role in (UserRole.MOTORISTA,UserRole.COMPRAS):
        with SessionLocal() as db: db.get(User,2).role=role;db.commit()
        for method,url,body in urls:
            assert client.request(method,url,headers=driver_headers,json=body).status_code==403
    assert client.get('/api/costs').status_code==401


def test_budget_plan_revision_guard_and_missing(client,admin_headers,assignment):
    pid,tid=assignment
    body=budget_body();body['plan_revision']=99
    assert client.put(f'/api/costs/plans/{pid}',headers=admin_headers,json=body).status_code==409
    assert client.get('/api/costs/plans/999',headers=admin_headers).status_code==404
    assert client.post('/api/costs/trips/999/expenses',headers=admin_headers,json=expense_body()).status_code==404


def test_zero_budget_and_explicit_zero_actual():
    row=SimpleNamespace(deleted=False,category='PEDAGIO',amount=Decimal('0'))
    result=costs.comparison({'total':'0'},[row],0,0)
    assert result['actual']=='0.00' and result['difference']=='0.00'
    assert result['variation_percent'] is None and result['cost_per_km'] is None


def test_master_access_and_missing_distance_denominator(client,master_headers,assignment):
    _,tid=assignment
    assert client.post(f'/api/costs/trips/{tid}/expenses',headers=master_headers,json=expense_body()).status_code==201
    with SessionLocal() as db:
        trip=db.get(Trip,tid);trip.km_percorrido=None;db.commit()
    metrics=client.get('/api/costs',headers=master_headers).json()['indicators']
    assert metrics['actual']=='10.25' and metrics['cost_per_km'] is None


def test_overview_has_bounded_query_count(client,admin_headers,assignment):
    from sqlalchemy import event
    from app.core.database import engine
    counts=[]
    def count(*args): counts.append(1)
    event.listen(engine,'before_cursor_execute',count)
    try:
        assert client.get('/api/costs',headers=admin_headers).status_code==200
        initial=len(counts)
        with SessionLocal() as db:
            for i in range(10):
                db.add(Trip(driver_id=1,vehicle_id=1,km_inicial=1000,status='FINALIZADA'))
            db.commit()
        counts.clear()
        response=client.get('/api/costs',headers=admin_headers)
        assert response.status_code==200 and len(response.json()['trips'])==11
        assert len(counts)==initial
    finally:
        event.remove(engine,'before_cursor_execute',count)


def test_delete_unstarted_plan_preserves_financial_history(client,admin_headers,assignment):
    pid,_=assignment
    with SessionLocal() as db:
        plan=db.get(RoutePlan,pid);plan.data={k:v for k,v in plan.data.items() if k!='trip_id'};db.commit()
    assert client.put(f'/api/costs/plans/{pid}',headers=admin_headers,json=budget_body()).status_code==200
    assert client.delete(f'/api/route-plans/{pid}?revision=0',headers=admin_headers).status_code==204
    preserved=client.get(f'/api/costs/plans/{pid}',headers=admin_headers)
    assert preserved.status_code==200 and preserved.json()['original']['total']=='207.74'
    body=budget_body();body.update(revision=1,plan_revision=1)
    assert client.put(f'/api/costs/plans/{pid}',headers=admin_headers,json=body).status_code==409


@pytest.mark.parametrize('source',['operation','destination','invoice'])
def test_pickups_are_not_completed_deliveries(client,admin_headers,assignment,source):
    pid,tid=assignment
    with SessionLocal() as db:
        plan=db.get(RoutePlan,pid)
        note={'number':'100','destination':{}}
        if source=='operation': note['operation']='PICKUP'
        if source=='destination': note['destination']['pickup_volume']=1
        if source=='invoice': db.scalar(select(TripInvoice).where(TripInvoice.trip_id==tid)).pickup_volume=1
        plan.data={**plan.data,'invoices':[note]};db.commit()
    assert client.post(f'/api/costs/trips/{tid}/expenses',headers=admin_headers,json=expense_body()).status_code==201
    row=client.get('/api/costs',headers=admin_headers).json()['trips'][0]
    assert row['metrics']['completed_deliveries']==0 and row['metrics']['cost_per_delivery'] is None


def test_period_reuses_operations_local_midnight(client,admin_headers,assignment):
    from datetime import datetime, UTC
    with SessionLocal() as db:
        db.get(Trip,assignment[1]).data_saida=datetime(2026,12,29,1,30,tzinfo=UTC);db.commit()
    assert len(client.get('/api/costs?start=2026-12-28&end=2026-12-28',headers=admin_headers).json()['trips'])==1
    assert client.get('/api/costs?start=2026-12-29&end=2026-12-29',headers=admin_headers).json()['trips']==[]


def test_delete_scheduled_template_preserves_budget(client,admin_headers,assignment):
    from datetime import datetime, UTC, timedelta
    from app.models.route_templates import RouteTemplate, RouteExecution
    pid,_=assignment
    with SessionLocal() as db:
        plan=db.get(RoutePlan,pid);plan.data={k:v for k,v in plan.data.items() if k!='trip_id'}
        template=RouteTemplate(created_by=1,data={'name':'Rota com orçamento'})
        db.add(template);db.flush();template_id=template.id
        start=datetime.now(UTC)
        db.add(RouteExecution(template_id=template_id,plan_id=pid,driver_id=1,vehicle_id=1,starts_at=start,
                              ends_at=start+timedelta(hours=1),request_key='scheduled-budget-key',created_by=1))
        db.commit()
    assert client.put(f'/api/costs/plans/{pid}',headers=admin_headers,json=budget_body()).status_code==200
    response=client.delete(f'/api/route-templates/{template_id}?revision=0',headers=admin_headers)
    assert response.status_code==204,response.text
    assert client.get(f'/api/costs/plans/{pid}',headers=admin_headers).json()['original']['total']=='207.74'
    with SessionLocal() as db:
        assert db.get(RoutePlan,pid).data['deleted'] is True
