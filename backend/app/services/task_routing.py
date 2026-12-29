"""Insert accepted tasks into the driver's operational route atomically."""
from copy import deepcopy
from math import isfinite

from fastapi import HTTPException
from sqlalchemy import select, update

from app.models import TripInvoice
from app.models.enums import DeliveryStatus
from app.models.route_plans import RoutePlan, RoutePlanVersion
from app.services import route_planning as provider
from app.services.deliveries import claim_revision
from app.services.trips import get_active_trip
from app.services.route_stops import invoice_destination, invoice_label, invoice_key
from app.services.routing_optimizer import plan_order


def insert_task(db, task, driver, selected_point=None):
    trip = get_active_trip(db, driver.id)
    if trip is None:
        return
    plan = db.scalar(select(RoutePlan).where(RoutePlan.data['trip_id'].as_integer() == trip.id))
    if plan is None or not plan.data.get('origin'):
        raise HTTPException(409, 'A viagem precisa de uma rota com origem para receber tarefas')
    data = deepcopy(plan.data)
    candidates = [selected_point] if selected_point is not None else provider.geocode(task.endereco)['candidates']
    if len(candidates) != 1:
        raise HTTPException(422, 'Informe um endereço mais preciso para a tarefa; não foi possível localizar uma única parada')
    point = {key: candidates[0][key] for key in ('latitude', 'longitude')}
    point['address'] = candidates[0].get('address', task.endereco)
    point['original_address'] = task.endereco
    point['manual_confirmed'] = selected_point is not None
    point['confirmed_by'] = driver.user_id if selected_point is not None else None
    label = f'Tarefa #{task.id}'
    point.update(task_id=task.id, title=task.titulo)
    def destination(invoice):
        point = invoice_destination(data, invoice)
        if point is None:
            raise HTTPException(409, 'Parada sem endereço no planejamento')
        return point

    invoices = sorted(trip.invoices, key=lambda n: (n.position, n.id))
    # Keep completed stops and the delivery currently being served in place.
    boundary = max((i + 1 for i, n in enumerate(invoices) if n.status != DeliveryStatus.PENDENTE), default=0)
    fixed, remaining = invoices[:boundary], invoices[boundary:]
    new = TripInvoice(trip_id=trip.id, numero_nota=label, volumes=0,
                      is_address_stop=True, status=DeliveryStatus.PENDENTE)
    pending = remaining + [new]
    start = destination(fixed[-1]) if fixed else data['origin']
    end = data.get('return_point') or data['origin']
    points = [start] + [point if n is new else destination(n) for n in pending] + [end]
    matrix = provider.matrix(points)
    notes = {invoice_label(data,n): n for n in data.get('invoices', [])}
    cargo_stops = []
    for invoice, location in zip(pending, points[1:-1]):
        note = notes.get(invoice.numero_nota)
        cargo_stops.append({**location, 'invoices':[invoice.numero_nota],
            'invoice_keys':[invoice_key(note)] if note else [], 'cargo':[note] if note else []})
    vehicle_data = provider.vehicle_planning_data(trip.vehicle)
    for field in ('weight_kg','volume_m3'):
        carried = [notes[n.numero_nota] for n in fixed if n.numero_nota in notes and (
            (notes[n.numero_nota].get('operation') == 'PICKUP' and n.status != DeliveryStatus.NAO_ENTREGUE) or
            (notes[n.numero_nota].get('operation', 'DELIVERY') == 'DELIVERY' and n.status == DeliveryStatus.NAO_ENTREGUE))]
        vehicle_data['carried_'+field] = sum(n.get(field) or 0 for n in carried)
        vehicle_data['carried_unknown_'+field] = any(n.get(field) is None for n in carried) or any(n.numero_nota not in notes for n in fixed)
    order, planning = plan_order(cargo_stops, matrix, vehicle=vehicle_data, objective=data.get('objective','duration'))
    if not planning['feasible']:
        raise HTTPException(422, 'Tarefa inviável na rota: ' + '; '.join(planning['violations']))
    result = provider.geometry([start] + [points[i] for i in order] + [end])
    if not all(isfinite(result[k]) and result[k] >= 0 for k in ('distance', 'duration')):
        raise HTTPException(422, 'Estimativa inválida do provedor')
    claim_revision(db, trip, trip.delivery_revision)
    db.add(new)
    for position, invoice in enumerate(fixed + [pending[i-1] for i in order], start=1):
        invoice.position = position
    data.setdefault('task_stops', []).append(point)
    data['stops'] = [destination(n) for n in fixed] + [points[i] for i in order]
    data['result'] = {**result, 'planning': planning, 'provider': provider.settings.routes_router_provider,
                      'algorithm': planning['algorithm'],
                      'remaining_route': True}
    changed = db.execute(update(RoutePlan).where(RoutePlan.id == plan.id, RoutePlan.revision == plan.revision)
                         .values(data=data, revision=plan.revision + 1),
                         execution_options={'synchronize_session': False})
    if changed.rowcount != 1:
        raise HTTPException(409, 'A rota mudou. Atualize antes de aceitar a tarefa')
    db.add(RoutePlanVersion(plan_id=plan.id, revision=plan.revision + 1,
                           data={'status': plan.status, **data}, created_by=driver.user_id))


def resolve_task_stop(db, task, cancelled=False):
    """Task actions must not leave a pending stop blocking trip completion."""
    trip = get_active_trip(db, task.driver_id) if task.driver_id else None
    stop = next((n for n in trip.invoices if n.numero_nota == f'Tarefa #{task.id}'), None) if trip else None
    if stop and stop.status in (DeliveryStatus.PENDENTE, DeliveryStatus.EM_ENTREGA):
        from app.models.entities import utcnow
        claim_revision(db, trip, trip.delivery_revision)
        stop.status = DeliveryStatus.NAO_ENTREGUE if cancelled else DeliveryStatus.ENTREGUE
        if cancelled:
            stop.occurrence_at = utcnow()
            stop.occurrence_note = 'Tarefa cancelada'
        else:
            stop.delivered_at = utcnow()
