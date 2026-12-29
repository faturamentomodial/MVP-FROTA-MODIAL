"""Risk-focused coverage for cargo, appointment and lifecycle constraints."""
from copy import deepcopy
from datetime import datetime
import pytest
from fastapi import HTTPException
from app.services import route_planning as provider, sankhya
from app.services.routing_optimizer import plan_order
from app.schemas.route_plans import PlanInput
from test_route_plans import fake_geometry, fake_matrix


def point(i):
    return dict(address=f'Rua logística {i}, São Paulo SP', latitude=-23.5+i*.001, longitude=-46.6)


def cargo(number, **extra):
    return dict(number=str(number), destination=point(number), volumes=2, weight_kg=40,
                volume_m3=1, service_minutes=10, **extra)


def body(notes=None):
    return dict(name='Planejamento inteligente', vehicle_id=1, driver_id=1, origin=point(0),
        return_point=point(90), departure_at='2026-12-28T08:00:00-03:00',
        invoices=notes if notes is not None else [cargo(1)])


@pytest.fixture
def configured(client, admin_headers, monkeypatch):
    monkeypatch.setattr(provider, 'matrix', fake_matrix)
    monkeypatch.setattr(provider, 'geometry', fake_geometry)
    response=client.put('/api/vehicles/1',headers=admin_headers,json={
        'max_weight_kg':100,'max_volume_m3':3,'average_km_l':6.5})
    assert response.status_code==200,response.text
    return client,admin_headers


def calculate(configured, data, optimize=True):
    client,headers=configured
    created=client.post('/api/route-plans',headers=headers,json=data)
    assert created.status_code==201,created.text
    url=f"/api/route-plans/{created.json()['id']}"
    response=client.post(url+'/calculate',headers=headers,json=dict(revision=0,optimize=optimize))
    assert response.status_code==200,response.text
    return url,response.json()


def test_single_stop_return_schedule_and_consumption(configured):
    url,plan=calculate(configured,body())
    p=plan['result']['planning']
    assert p['feasible'] and p['total_weight_kg']==40 and p['total_volume_m3']==1
    assert p['weight_occupancy_percent']==40 and p['total_volumes']==2
    # Two matrix legs, including a distinct return point.
    assert p['distance_m']==200 and p['total_seconds']==620
    assert datetime.fromisoformat(p['return_at']).hour==8
    assert p['vehicle_snapshot']['average_km_l']==6.5
    assert plan['result']['return_to_origin'] is False
    client,headers=configured
    assert client.post(url+'/confirm',headers=headers,json={'revision':1}).status_code==200
    assert client.post(url+'/calculate',headers=headers,json={'revision':2}).status_code==409


def test_delivery_before_pickup_search_and_manual_violation(configured):
    notes=[cargo(1,operation='PICKUP'),cargo(2)]
    # 70 kg delivery + 70 kg pickup: pickup-first violates capacity.
    for n in notes:n['weight_kg']=70
    url,plan=calculate(configured,body(notes))
    assert [n['number'] for n in plan['invoices']]==['2','1']
    assert plan['result']['planning']['peak_weight_kg']==70
    assert plan['result']['planning']['algorithm']=='constrained-exhaustive'
    url,manual=calculate(configured,body(notes),False)
    assert [n['number'] for n in manual['invoices']]==['1','2']
    assert not manual['result']['planning']['feasible']
    client,headers=configured
    assert client.post(url+'/confirm',headers=headers,json={'revision':1}).status_code==422


def test_over_capacity_unknown_fields_and_no_stop_removed(configured):
    data=body([cargo(1),cargo(2),cargo(3)])
    data['invoices'][1]['weight_kg']=None
    data['invoices'][0]['weight_kg']=110
    _,plan=calculate(configured,data)
    p=plan['result']['planning']
    assert not p['feasible'] and len(plan['invoices'])==3
    assert p['total_weight_kg'] is None and p['weight_occupancy_percent'] is None
    assert any('excede' in v for v in p['violations'])
    data=body();data['invoices'][0].update(weight_kg=None,volume_m3=None,service_minutes=None)
    _,plan=calculate(configured,data)
    p=plan['result']['planning']
    assert p['feasible'] and p['return_at'] is None and p['total_seconds'] is None
    assert p['total_volume_m3'] is None and p['warnings']


def test_windows_known_restrictions_and_timezone_validation(configured):
    data=body();data['invoices'][0]['window_end']='2026-12-28T07:00:00-03:00'
    _,plan=calculate(configured,data)
    assert not plan['result']['planning']['feasible']
    assert any('janela' in v for v in plan['result']['planning']['violations'])
    data=body();data['invoices'][0]['forbidden_vehicle_types']=['Baú']
    _,plan=calculate(configured,data)
    assert any('proibido' in v for v in plan['result']['planning']['violations'])
    data=body();data['departure_at']='2026-12-28T08:00:00'
    with pytest.raises(ValueError):PlanInput.model_validate(data)


def test_duplicate_identity_disambiguation_and_redelivery(configured):
    client,headers=configured
    a=cargo(1,external_id='100',company='1',series='A')
    duplicate=deepcopy(a);duplicate['number']='9'
    assert client.post('/api/route-plans',headers=headers,json=body([a,duplicate])).status_code==422
    b=deepcopy(a);b.update(external_id='101',company='2')
    url,plan=calculate(configured,body([a,b]))
    assert len(plan['invoices'])==2 and len(set(plan['stops'][0]['invoices']))==2
    # The same invoice on a different draft/vehicle trip is allowed.
    assert client.post('/api/route-plans',headers=headers,json=body([a])).status_code==201
    b=deepcopy(a);b['number']='01';b['external_id']=None;a['external_id']=None
    assert client.post('/api/route-plans',headers=headers,json=body([a,b])).status_code==422


def test_vehicle_edit_revalidates_confirmation_and_stale_revision(configured):
    client,headers=configured
    url,plan=calculate(configured,body())
    client.put('/api/vehicles/1',headers=headers,json={'max_weight_kg':30})
    assert client.post(url+'/confirm',headers=headers,json={'revision':1}).status_code==422
    current=client.get(url,headers=headers).json()
    assert current['revision']==1 and current['status']=='RASCUNHO'
    assert client.put(url,headers=headers,json={**body(),'revision':0}).status_code==409


def test_batch_lookup_units_unknowns_and_unavailable(configured,monkeypatch):
    client,headers=configured
    seen=[]
    def rows(sql):
        seen.append(sql)
        return [dict(NUMNOTA=1,NUNOTA=10,CODEMP=1,QTDVOL=2,NOMEPARC='Cliente',NOMEEND='Teste',NOMECID='São Paulo',PLANNING_WEIGHT=2000,PLANNING_VOLUME=500)]
    monkeypatch.setattr(sankhya,'query',rows)
    monkeypatch.setattr(sankhya.settings,'sankhya_weight_field','PESO_VALIDADO')
    monkeypatch.setattr(sankhya.settings,'sankhya_weight_unit','g')
    monkeypatch.setattr(sankhya.settings,'sankhya_volume_field','CUBAGEM_VALIDADA')
    monkeypatch.setattr(sankhya.settings,'sankhya_volume_unit','l')
    response=client.post('/api/route-plans/invoice-lookup-batch',headers=headers,json={'numbers':['1','2','1']})
    assert response.status_code==200 and len(seen)==1 and 'IN (1,2)' in seen[0]
    invoice=response.json()['invoices'][0]
    assert invoice['weight_kg']==2 and invoice['volume_m3']==.5
    assert invoice['field_sources']['weight_kg']=='SANKHYA'
    monkeypatch.setattr(sankhya.settings,'sankhya_weight_unit',None)
    assert sankhya.lookup_invoice('1')[0]['weight_kg'] is None
    assert client.post('/api/route-plans/invoice-lookup-batch',headers=headers,json={'numbers':['1 OR 1=1']}).status_code==422
    def fail(sql):raise HTTPException(503,'Sankhya indisponível')
    monkeypatch.setattr(sankhya,'query',fail)
    assert client.post('/api/route-plans/invoice-lookup-batch',headers=headers,json={'numbers':['1']}).status_code==503


def test_manual_nonadjacent_address_visits_preserved(configured):
    notes=[cargo(1),cargo(2),cargo(3)]
    notes[2]['destination']=notes[0]['destination']
    _,plan=calculate(configured,body(notes),False)
    assert [n['number'] for n in plan['invoices']]==['1','2','3']
    assert len(plan['stops'])==3


def test_long_route_bounded_search_preserves_all_stops():
    stops=[dict(address=f'Parada {i}',cargo=[dict(operation='PICKUP' if i==0 else 'DELIVERY',weight_kg=1,volume_m3=0,service_minutes=0)]) for i in range(100)]
    n=len(stops)+2
    matrix={k:[[0 if i==j else 1 for j in range(n)] for i in range(n)] for k in ('durations','distances')}
    order,p=plan_order(stops,matrix,vehicle={'max_weight_kg':99,'max_volume_m3':1})
    assert len(order)==100 and set(order)==set(range(1,101)) and p['feasible']
    assert p['algorithm']=='bounded-beam-8x8' and not p['optimality_proven']


def test_template_booking_revalidates_capacity(configured):
    from app.services.route_scheduling import today
    client,headers=configured
    data=body();data.pop('vehicle_id');data.pop('driver_id');data.pop('departure_at')
    created=client.post('/api/route-templates',headers=headers,json=data)
    assert created.status_code==201,created.text
    id=created.json()['id']
    calculated=client.post(f'/api/route-templates/{id}/calculate',headers=headers,json={'revision':0})
    assert calculated.status_code==200,calculated.text
    booking=dict(template_id=id,template_revision=1,date=today().isoformat(),departure_time='08:00',vehicle_id=1,driver_id=1,request_key='stage-two-booking')
    client.put('/api/vehicles/1',headers=headers,json={'max_volume_m3':.5})
    assert client.post('/api/route-executions',headers=headers,json=booking).status_code==422
    client.put('/api/vehicles/1',headers=headers,json={'max_volume_m3':2})
    response=client.post('/api/route-executions',headers=headers,json=booking)
    assert response.status_code==201,response.text
    assert response.json()['snapshot']['result']['planning']['return_at']


def test_operations_consumes_one_saved_forecast(configured):
    client,headers=configured
    url,plan=calculate(configured,body())
    confirmed=client.post(url+'/confirm',headers=headers,json={'revision':1})
    assert confirmed.status_code==200,confirmed.text
    data=client.get('/api/operations',headers=headers).json()
    route=next(r for r in data['routes'] if r['plan_id']==plan['id'])
    p=confirmed.json()['result']['planning']
    assert route['return_at']==p['return_at'] and route['arrival_at']==p['timeline'][0]['arrival_at']
    assert route['planned_geometry']==plan['result']['geometry']
    assert route['actual_distance_km'] is None
