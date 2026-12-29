"""Read projection over existing operational modules. No writes or provider calls."""
from datetime import UTC, datetime, timedelta
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload, raiseload
from app.core.config import settings
from app.models import Checklist, Driver, Occurrence, Trip, Vehicle
from app.models.entities import TrackingPositionRecord, VehicleTracking
from app.models.enums import VehicleStatus, DeliveryStatus, OccurrenceStatus, ChecklistStatus
from app.models.route_plans import RoutePlan
from app.models.route_templates import RouteExecution
from app.models.tracking_sync import TrackingSyncState
from app.services.deliveries import UNRESOLVED
from app.services.trips import ACTIVE_TRIP_STATUSES
from app.services.route_stops import invoice_destination, invoice_label
from app.services.route_scheduling import projected_execution_status
from app.services.tracking import as_utc, provider, position_quality


def snapshot(db, start, end, driver_id=None, vehicle_id=None, route_id=None, status=None, now=None,
             include_active=False, situation=None):
    now = now or datetime.now(UTC)
    start, end = as_utc(start), as_utc(end)
    vehicles = list(db.scalars(select(Vehicle).order_by(Vehicle.placa)))
    drivers = {d.id: d for d in db.scalars(select(Driver))}
    selected_trips = select(Trip.id).where(or_(
        (Trip.data_saida >= start) & (Trip.data_saida < end),
        Trip.status.in_(ACTIVE_TRIP_STATUSES) if include_active else False))
    trips = {t.id: t for t in db.scalars(select(Trip).where(Trip.id.in_(selected_trips)).options(
        selectinload(Trip.invoices), raiseload('*')))}
    active_trips = {t.vehicle_id: t for t in db.scalars(select(Trip).where(
        Trip.status.in_(ACTIVE_TRIP_STATUSES)).options(raiseload('*')))}
    executions = {e.plan_id: e for e in db.scalars(select(RouteExecution).where(
        or_((RouteExecution.starts_at < end) & (RouteExecution.ends_at >= start),
            RouteExecution.plan_id.in_(select(RoutePlan.id).where(
                RoutePlan.data['trip_id'].as_integer().in_(selected_trips))))))}
    plans = list(db.scalars(select(RoutePlan).where(or_(
        RoutePlan.data['trip_id'].as_integer().in_(selected_trips),
        RoutePlan.id.in_(executions),
        (RoutePlan.status == 'CONFIRMADO') & RoutePlan.data['trip_id'].as_integer().is_(None)
        & RoutePlan.data['execution_date'].as_string().is_(None)
        & (RoutePlan.created_at >= start) & (RoutePlan.created_at < end)))))
    # A scheduled interval can overlap the selected day while its trip started
    # the previous day. Resolve those references in one batch, so it cannot be
    # misclassified as an unstarted execution or produce a false departure alert.
    referenced = {p.data['trip_id'] for p in plans if p.data.get('trip_id')} - trips.keys()
    if referenced:
        trips.update({t.id: t for t in db.scalars(select(Trip).where(Trip.id.in_(referenced)).options(
            selectinload(Trip.invoices), raiseload('*')))})
    links = {v.vehicle_id: v for v in db.scalars(select(VehicleTracking))}
    latest = select(TrackingPositionRecord.vehicle_id, func.max(TrackingPositionRecord.recorded_at).label('time')).group_by(TrackingPositionRecord.vehicle_id).subquery()
    positions = {p.vehicle_id: p for p in db.scalars(select(TrackingPositionRecord).join(latest,
        (TrackingPositionRecord.vehicle_id == latest.c.vehicle_id) & (TrackingPositionRecord.recorded_at == latest.c.time)))}
    occurrences = list(db.scalars(select(Occurrence).where(
        Occurrence.status.in_([OccurrenceStatus.ABERTA, OccurrenceStatus.EM_ANALISE])).options(raiseload('*'))))
    checklists = list(db.scalars(
        select(Checklist).where(Checklist.status == ChecklistStatus.COM_PROBLEMAS,
            Checklist.trip_id.in_(trips)).options(raiseload('*'))))
    state = db.get(TrackingSyncState, 'POSITRON')
    alerts = {}
    def alert(key, category, priority, title, href, vehicle=None, driver=None, route=None):
        if vehicle_id and vehicle_id != vehicle or driver_id and driver_id != driver or route_id and route_id != route:
            return
        alerts[key] = dict(id=key, category=category, priority=priority, title=title, href=href,
                           vehicle_id=vehicle, driver_id=driver, route_id=route)

    vehicle_by_id = {v.id: v for v in vehicles}
    def matches_situation(vid):
        if not situation:
            return True
        vehicle = vehicle_by_id.get(vid)
        if vehicle is None:
            return False
        if situation == 'SEM_COMUNICACAO':
            return position_quality(links.get(vid), positions.get(vid), now) in ('SEM_COMUNICACAO', 'AGUARDANDO_POSICAO')
        return vehicle.status.value == situation

    rows = []
    by_trip = {p.data.get('trip_id'): p for p in plans if p.data.get('trip_id')}
    candidates = [(p, trips.get(p.data.get('trip_id')), executions.get(p.id)) for p in plans]
    candidates += [(None, t, None) for t in trips.values() if t.id not in by_trip]
    route_for_trip = {}
    for plan, trip, execution in candidates:
        data = plan.data if plan else {}
        rid = f'plano-{plan.id}' if plan else f'viagem-{trip.id}'
        if trip:
            route_for_trip[trip.id] = rid
        vid = trip.vehicle_id if trip else data.get('vehicle_id')
        did = trip.driver_id if trip else data.get('driver_id')
        if not matches_situation(vid):
            continue
        route_status = projected_execution_status(execution.status if execution else '', trip)
        if not trip and plan.status != 'CONFIRMADO':
            continue
        if vehicle_id and vehicle_id != vid or driver_id and driver_id != did or route_id and route_id != rid or status and status != route_status:
            continue
        stops = []
        result = data.get('result') or {}
        planning = result.get('planning') or {}
        planned_labels = [invoice_label(data,n) for n in data.get('invoices', [])]
        actual_labels = [n.numero_nota for n in sorted(trip.invoices, key=lambda n:(n.position,n.id))] if trip else planned_labels
        schedule_valid = actual_labels == planned_labels and not result.get('remaining_route')
        forecasts = {label:step.get('arrival_at') for step in planning.get('timeline', []) for label in step.get('invoices', [])} if schedule_valid else {}
        if trip:
            for invoice in sorted(trip.invoices, key=lambda n: (n.position, n.id)):
                point = invoice_destination(data, invoice) or {}
                note = next((n for n in data.get('invoices', []) if invoice_label(data,n) == invoice.numero_nota), {})
                kind = 'COLETA' if note.get('operation') == 'PICKUP' or point.get('pickup_volume') is not None or invoice.pickup_volume is not None else 'PARADA' if invoice.is_address_stop else 'ENTREGA'
                stops.append(dict(id=invoice.id, label=invoice.numero_nota, address=point.get('address'),
                    kind=kind, status=invoice.status.value, planned_arrival_at=forecasts.get(invoice.numero_nota)))
                if invoice.status == DeliveryStatus.NAO_ENTREGUE:
                    alert(f'entrega-{invoice.id}', 'ENTREGA_NAO_REALIZADA', 'ALTA',
                          f'{invoice.numero_nota}: atendimento não realizado', f'/admin/viagens/{trip.id}', vid, did, rid)
        else:
            entries = [(p, f'Parada {i}', {}) for i,p in enumerate(data.get('addresses', []),1)] or [
                (n.get('destination', {}), invoice_label(data,n), n) for n in data.get('invoices', [])]
            for i, (point, label, note) in enumerate(entries, 1):
                stops.append(dict(id=i, label=label, address=point.get('address'),
                    kind='COLETA' if note.get('operation') == 'PICKUP' or point.get('pickup_volume') is not None else 'PARADA' if data.get('addresses') else 'ENTREGA',
                    status='PENDENTE', planned_arrival_at=forecasts.get(label)))
        total = len(stops)
        completed = sum(s['status'] == 'ENTREGUE' for s in stops)
        failed = sum(s['status'] == 'NAO_ENTREGUE' for s in stops)
        pending = [s for s in stops if s['status'] in UNRESOLVED]
        delay = None
        if execution and execution.departure_time and route_status == 'PROGRAMADA' and now > as_utc(execution.starts_at):
            delay = int((now - as_utc(execution.starts_at)).total_seconds() // 60)
            alert(f'atraso-{execution.id}', 'ATRASO', 'ALTA', 'Saída programada ainda não iniciada',
                  '/admin/rotas', vid, did, rid)
        rows.append(dict(id=rid, name=data.get('name') or f'Viagem #{trip.id}', plan_id=plan.id if plan else None,
            trip_id=trip.id if trip else None, vehicle_id=vid, driver_id=did,
            status=route_status, starts_at=as_utc(execution.starts_at) if execution else as_utc(trip.data_saida) if trip else None,
            total=total, completed=completed, failed=failed, pending=len(pending),
            progress_percent=round((completed + failed) / total * 100, 1) if total else None,
            deliveries=dict(pending=sum(s['kind']=='ENTREGA' and s['status'] in UNRESOLVED for s in stops), completed=sum(s['kind']=='ENTREGA' and s['status']=='ENTREGUE' for s in stops)),
            pickups=dict(pending=sum(s['kind']=='COLETA' and s['status'] in UNRESOLVED for s in stops), completed=sum(s['kind']=='COLETA' and s['status']=='ENTREGUE' for s in stops)),
            next_stops=pending[:3], delay_minutes=delay,
            arrival_at=pending[0].get('planned_arrival_at') if pending else None,
            return_at=planning.get('return_at') if schedule_valid else None,
            planned_geometry=result.get('geometry'), planned_distance_m=result.get('distance'),
            actual_distance_km=(trip.km_final-trip.km_inicial) if trip and trip.km_final is not None else None,
            distance_difference_km=((trip.km_final-trip.km_inicial)-result['distance']/1000) if trip and trip.km_final is not None and result.get('distance') is not None and not result.get('remaining_route') else None,
            estimate_reason='Horários do planejamento; não recalculados a partir do GPS atual.' if schedule_valid and planning.get('return_at') else 'Sem duração por trecho, tempo de atendimento e previsão validada a partir da posição atual.',
            href=f'/admin/viagens/{trip.id}' if trip else '/admin/rotas'))
    route_vehicles = {r['vehicle_id'] for r in rows}
    fleet = []
    for vehicle in vehicles:
        if not matches_situation(vehicle.id):
            continue
        trip = active_trips.get(vehicle.id)
        did = trip.driver_id if trip else None
        if vehicle_id and vehicle_id != vehicle.id or driver_id and driver_id != did and vehicle.id not in route_vehicles:
            continue
        if (route_id or status) and vehicle.id not in route_vehicles:
            continue
        link, position = links.get(vehicle.id), positions.get(vehicle.id)
        quality = position_quality(link, position, now)
        if quality == 'SEM_COMUNICACAO' or quality == 'AGUARDANDO_POSICAO':
            alert(f'gps-{vehicle.id}', 'SEM_COMUNICACAO', 'ALTA' if trip else 'MEDIA',
                  f'{vehicle.placa}: posição GPS desatualizada' if position else f'{vehicle.placa}: aguardando primeira posição GPS',
                  f'/admin/rastreamento?vehicle_id={vehicle.id}', vehicle.id, did,
                  route_for_trip.get(trip.id) if trip else None)
        fleet.append(dict(vehicle_id=vehicle.id, placa=vehicle.placa, modelo=f'{vehicle.marca} {vehicle.modelo}',
            tipo=vehicle.tipo, status=quality, operational_status=vehicle.status.value, active=vehicle.ativo,
            trip_id=trip.id if trip else None, driver_id=did, driver_name=drivers[did].nome if did in drivers else None,
            position=dict(latitude=position.latitude, longitude=position.longitude, recorded_at=as_utc(position.recorded_at),
                          speed=position.speed, address=position.address) if position and link and link.active else None))
    selected_vids = {v['vehicle_id'] for v in fleet}
    for occurrence in occurrences:
        if occurrence.vehicle_id not in selected_vids:
            continue
        # The delivery alert already links to its occurrence through the trip.
        if occurrence.invoice_id and f'entrega-{occurrence.invoice_id}' in alerts:
            alerts[f'entrega-{occurrence.invoice_id}']['href'] = f'/admin/ocorrencias?occurrence={occurrence.id}'
            continue
        alert(f'ocorrencia-{occurrence.id}', 'OCORRENCIA', 'ALTA' if occurrence.tipo.value in ('ACIDENTE', 'ATRASO') else 'MEDIA',
              occurrence.descricao, f'/admin/ocorrencias?occurrence={occurrence.id}', occurrence.vehicle_id,
              occurrence.driver_id, route_for_trip.get(occurrence.trip_id))
    for checklist in checklists:
        if checklist.vehicle_id in selected_vids:
            alert(f'checklist-{checklist.id}', 'CHECKLIST', 'ALTA', 'Checklist com problemas registrados',
                  f'/admin/viagens/{checklist.trip_id}', checklist.vehicle_id, checklist.driver_id, route_for_trip.get(checklist.trip_id))
    if not provider.configured:
        alert('integracao-positron', 'INTEGRACAO', 'ALTA', 'Pósitron não configurada', '/admin/rastreamento')
    elif state and state.error:
        alert('integracao-positron', 'INTEGRACAO', 'ALTA', state.error, '/admin/rastreamento')
    elif not state or not state.last_success_at or now - as_utc(state.last_success_at) > timedelta(seconds=settings.tracking_poll_seconds*3):
        alert('integracao-positron', 'INTEGRACAO', 'MEDIA', 'Sincronização Pósitron sem sucesso recente', '/admin/rastreamento')
    ranks = {'ALTA': 0, 'MEDIA': 1, 'BAIXA': 2}
    return dict(filter_options=dict(vehicles=[dict(id=v.id, name=v.placa) for v in vehicles],
            drivers=[dict(id=d.id, name=d.nome) for d in drivers.values()],
            routes=[dict(id=f'plano-{p.id}' if p else f'viagem-{t.id}',
                         name=p.data.get('name') or f'Plano #{p.id}' if p else f'Viagem #{t.id}') for p,t,e in candidates]),
        generated_at=now, period=dict(start=start, end=end), vehicles=fleet, routes=rows,
        drivers=[dict(id=d.id, name=d.nome, active=any(v['driver_id']==d.id and v['trip_id'] for v in fleet))
                 for d in drivers.values() if not driver_id or driver_id==d.id],
        alerts=sorted(alerts.values(), key=lambda a:(ranks[a['priority']], a['id'])),
        integration=dict(configured=provider.configured, enabled=settings.tracking_sync_enabled,
            last_success_at=as_utc(state.last_success_at) if state and state.last_success_at else None,
            last_attempt_at=as_utc(state.last_attempt_at) if state and state.last_attempt_at else None,
            next_attempt_at=as_utc(state.next_attempt_at) if state and state.next_attempt_at else None,
            failures=state.failures if state else 0, error=state.error if state else None),
        indicators=dict(available=sum(v['active'] and v['operational_status']==VehicleStatus.DISPONIVEL for v in fleet),
            traveling=sum(v['trip_id'] is not None for v in fleet), drivers_active=len({v['driver_id'] for v in fleet if v['trip_id']}),
            scheduled=sum(r['status']=='PROGRAMADA' for r in rows), ongoing=sum(r['status']=='EM_ANDAMENTO' for r in rows),
            finished=sum(r['status']=='FINALIZADA' for r in rows), delayed=sum(r['delay_minutes'] is not None for r in rows),
            deliveries_pending=sum(r['deliveries']['pending'] for r in rows), deliveries_completed=sum(r['deliveries']['completed'] for r in rows),
            pickups_pending=sum(r['pickups']['pending'] for r in rows), pickups_completed=sum(r['pickups']['completed'] for r in rows)))
