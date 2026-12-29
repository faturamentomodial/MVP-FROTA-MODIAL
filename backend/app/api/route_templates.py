from copy import deepcopy
from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select, update, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, raiseload
from app.api.dependencies import require_admin, require_operations
from app.core.database import get_db
from app.models import Driver, Vehicle, Pickup, Trip
from app.models.route_plans import RoutePlan, RoutePlanVersion
from app.models.route_templates import RouteTemplate, RouteExecution
from app.schemas.route_templates import TemplateInput, ExecutionInput
from app.schemas.route_plans import CalculateInput, RevisionInput
from app.services import route_planning as provider
from app.services.route_scheduling import LOCAL, today, execution_status, projected_execution_status, check_conflicts, period_bounds

router = APIRouter(tags=['Rotas estabelecidas'], dependencies=[Depends(require_operations)])


def load(db, model, id):
    item = db.get(model, id)
    if not item or (model is RouteTemplate and item.data.get('deleted', False)):
        raise HTTPException(404, 'Rota ou programação não encontrada')
    return item


def output(item):
    return {'id': item.id, 'revision': item.revision, 'status': 'ATIVA' if item.data['active'] else 'INATIVA', **item.data}


def write_template(db, item, revision, data):
    changed = db.execute(update(RouteTemplate).where(RouteTemplate.id == item.id, RouteTemplate.revision == revision)
                         .values(data=data, revision=revision+1), execution_options={'synchronize_session': False})
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, 'Rota alterada. Recarregue antes de salvar')
    db.commit()
    db.refresh(item)
    return output(item)


@router.get('/route-templates')
def list_templates(db: Session = Depends(get_db), limit: int = Query(100, ge=1, le=100), offset: int = Query(0, ge=0)):
    return [output(item) for item in db.scalars(select(RouteTemplate).where(RouteTemplate.data['deleted'].as_boolean().is_not(True)).order_by(RouteTemplate.id.desc()).limit(limit).offset(offset))]


@router.post('/route-templates', status_code=201, dependencies=[Depends(require_admin)])
def create(payload: TemplateInput, db: Session = Depends(get_db), user=Depends(require_admin)):
    item = RouteTemplate(data={**payload.model_dump(mode='json', exclude={'revision'}), 'stops': [], 'result': None}, created_by=user.id)
    db.add(item)
    db.commit()
    return output(item)


@router.get('/route-templates/{id}')
def detail(id: int, db: Session = Depends(get_db)):
    return output(load(db, RouteTemplate, id))


@router.put('/route-templates/{id}', dependencies=[Depends(require_admin)])
def edit(id: int, payload: TemplateInput, db: Session = Depends(get_db)):
    return write_template(db, load(db, RouteTemplate, id), payload.revision,
                          {**payload.model_dump(mode='json', exclude={'revision'}), 'stops': [], 'result': None})


def remove_unstarted_execution(db, item):
    from app.services.costs import has_budget
    plan = load(db, RoutePlan, item.plan_id)
    if plan.data.get('trip_id'):
        return False
    # Claim the same plan row as trip creation before removing its children.
    claimed = db.execute(update(RoutePlan).where(
        RoutePlan.id == plan.id, RoutePlan.revision == plan.revision,
        RoutePlan.data['trip_id'].as_integer().is_(None)
    ).values(revision=plan.revision+1, data={**plan.data, 'deleted': True}), execution_options={'synchronize_session': False})
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, 'Programacao alterada ou iniciada. Recarregue')
    db.execute(delete(RouteExecution).where(RouteExecution.id == item.id))
    if not has_budget(db, plan.id):
        db.execute(delete(RoutePlanVersion).where(RoutePlanVersion.plan_id == plan.id))
        db.execute(delete(RoutePlan).where(RoutePlan.id == plan.id))
    return True


@router.delete('/route-templates/{id}', status_code=204, dependencies=[Depends(require_admin)])
def delete_template(id: int, revision: int = Query(..., ge=0), db: Session = Depends(get_db)):
    item = load(db, RouteTemplate, id)
    claimed = db.execute(update(RouteTemplate).where(
        RouteTemplate.id == id, RouteTemplate.revision == revision
    ).values(data={**item.data, 'active': False, 'deleted': True}, revision=revision+1),
        execution_options={'synchronize_session': False})
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, 'Rota alterada. Recarregue antes de excluir')
    db.execute(update(Pickup).where(Pickup.route_template_id == id).values(route_template_id=None))
    for execution in list(db.scalars(select(RouteExecution).where(RouteExecution.template_id == id))):
        remove_unstarted_execution(db, execution)
    # Started trips still reference their template; retain only that required parent.
    if db.scalar(select(RouteExecution.id).where(RouteExecution.template_id == id).limit(1)) is None:
        db.execute(delete(RouteTemplate).where(RouteTemplate.id == id))
    db.commit()
    return Response(status_code=204)


@router.post('/route-templates/{id}/duplicate', status_code=201, dependencies=[Depends(require_admin)])
def duplicate(id: int, db: Session = Depends(get_db), user=Depends(require_admin)):
    data = deepcopy(load(db, RouteTemplate, id).data)
    data['name'] = (data['name'][:150] + ' (cópia)')
    item = RouteTemplate(data=data, created_by=user.id)
    db.add(item)
    db.commit()
    return output(item)


@router.post('/route-templates/{id}/calculate', dependencies=[Depends(require_admin)])
def calculate(id: int, payload: CalculateInput, db: Session = Depends(get_db)):
    item = load(db, RouteTemplate, id)
    if item.revision != payload.revision:
        raise HTTPException(409, 'Recarregue a rota antes de calcular')
    data = deepcopy(item.data)
    data = provider.calculate_planning(data, optimize=payload.optimize, require_matrix=False)
    return write_template(db, item, payload.revision, data)


def execution_output(db, item, *, related=None):
    plan = related[RoutePlan][item.plan_id] if related is not None else load(db, RoutePlan, item.plan_id)
    driver = related[Driver][item.driver_id] if related is not None else db.get(Driver, item.driver_id)
    vehicle = related[Vehicle][item.vehicle_id] if related is not None else db.get(Vehicle, item.vehicle_id)
    trip_id = plan.data.get('trip_id')
    trip = related[Trip].get(trip_id) if related is not None else db.get(Trip, trip_id) if trip_id else None
    # SQLite returns naive timestamps; persisted values are always UTC.
    from datetime import UTC
    start = item.starts_at.replace(tzinfo=UTC) if item.starts_at.tzinfo is None else item.starts_at
    return {'id': item.id, 'revision': item.revision, 'template_id': item.template_id,
            'template_revision': plan.data['template_revision'], 'plan_id': item.plan_id,
            'name': plan.data['name'], 'date': start.astimezone(LOCAL).date(),
            'departure_time': item.departure_time, 'driver_id': item.driver_id, 'vehicle_id': item.vehicle_id,
            'driver_name': driver.nome, 'vehicle_plate': vehicle.placa,
            'status': projected_execution_status(item.status, trip), 'notes': item.notes, 'trip_id': trip_id,
            'snapshot': deepcopy(plan.data), 'request_key': item.request_key}


@router.get('/route-executions', dependencies=[Depends(require_admin)])
def list_executions(date_from: date, date_to: date, driver_id: int | None = None,
                    vehicle_id: int | None = None, status: str | None = None, db: Session = Depends(get_db)):
    if date_to < date_from or (date_to-date_from).days > 90:
        raise HTTPException(422, 'Selecione um intervalo de até 90 dias')
    # Convert explicitly to UTC: SQLite's timezone-aware DateTime drops offsets.
    first, end = period_bounds(date_from, date_to)
    stmt = select(RouteExecution).where(
        RouteExecution.starts_at >= first,
        RouteExecution.starts_at < end)
    if driver_id:
        stmt = stmt.where(RouteExecution.driver_id == driver_id)
    if vehicle_id:
        stmt = stmt.where(RouteExecution.vehicle_id == vehicle_id)
    stmt = stmt.join(RouteTemplate, RouteExecution.template_id == RouteTemplate.id).where(
        RouteTemplate.data['deleted'].as_boolean().is_not(True))
    if status is None:
        stmt = stmt.where(RouteExecution.status != 'CANCELADA')
    items = list(db.scalars(stmt.order_by(RouteExecution.starts_at, RouteExecution.id)))
    related = {}
    for model, ids in ((RoutePlan, {e.plan_id for e in items}), (Driver, {e.driver_id for e in items}),
                       (Vehicle, {e.vehicle_id for e in items})):
        related[model] = {row.id: row for row in db.scalars(select(model).where(model.id.in_(ids)))} if ids else {}
    trip_ids = {p.data['trip_id'] for p in related[RoutePlan].values() if p.data.get('trip_id')}
    related[Trip] = {t.id: t for t in db.scalars(select(Trip).where(Trip.id.in_(trip_ids)).options(raiseload('*')))} if trip_ids else {}
    rows = [execution_output(db, item, related=related) for item in items]
    return [row for row in rows if status is None or row['status'] == status]


@router.get('/route-executions/{id}', dependencies=[Depends(require_admin)])
def execution_detail(id: int, db: Session = Depends(get_db)):
    return execution_output(db, load(db, RouteExecution, id))


@router.post('/route-executions', status_code=201, dependencies=[Depends(require_admin)])
def schedule(payload: ExecutionInput, db: Session = Depends(get_db), user=Depends(require_admin)):
    existing = db.scalar(select(RouteExecution).where(RouteExecution.request_key == payload.request_key))
    if existing:
        out = execution_output(db, existing)
        if any(out[key] != value for key, value in {
            'template_id': payload.template_id, 'template_revision': payload.template_revision,
            'date': payload.date, 'driver_id': payload.driver_id, 'vehicle_id': payload.vehicle_id,
            'departure_time': payload.departure_time.strftime('%H:%M') if payload.departure_time else None,
            'notes': payload.notes}.items()):
            raise HTTPException(409, 'Chave de programação já utilizada com outros dados')
        return out
    template = load(db, RouteTemplate, payload.template_id)
    if not template.data['active'] or not template.data['result']:
        raise HTTPException(422, 'Ative e calcule a rota antes de programar')
    if template.revision != payload.template_revision:
        raise HTTPException(409, 'Rota alterada. Recarregue antes de programar')
    if payload.date < today():
        raise HTTPException(422, 'Não é possível programar em data passada')
    snapshot = deepcopy(template.data)
    start, end = check_conflicts(db, payload, snapshot)
    if any(n.get('volumes') is None for n in snapshot.get('invoices', [])):
        raise HTTPException(422, 'Preencha os volumes antes de programar')
    if (snapshot.get('result') or {}).get('planning', {}).get('feasible') is False:
        raise HTTPException(422, 'Corrija as violações antes de programar')
    snapshot.update(template_id=template.id, template_revision=template.revision,
                    driver_id=payload.driver_id, vehicle_id=payload.vehicle_id,
                    execution_date=payload.date.isoformat(), execution_notes=payload.notes,
                    departure_time=payload.departure_time.strftime('%H:%M') if payload.departure_time else None)
    plan = RoutePlan(data=snapshot, status='CONFIRMADO', created_by=user.id)
    db.add(plan)
    try:
        db.flush()
        db.add(RoutePlanVersion(plan_id=plan.id, revision=0, data={'status': 'CONFIRMADO', **deepcopy(snapshot)}, created_by=user.id))
        execution = RouteExecution(template_id=template.id, plan_id=plan.id, driver_id=payload.driver_id,
            vehicle_id=payload.vehicle_id, starts_at=start, ends_at=end, notes=payload.notes,
            departure_time=payload.departure_time.strftime('%H:%M') if payload.departure_time else None,
            request_key=payload.request_key, created_by=user.id)
        db.add(execution)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, 'Programação já registrada. Atualize a semana') from exc
    return execution_output(db, execution)


@router.put('/route-executions/{id}', dependencies=[Depends(require_admin)])
def reschedule(id: int, payload: ExecutionInput, db: Session = Depends(get_db)):
    item = load(db, RouteExecution, id)
    plan = load(db, RoutePlan, item.plan_id)
    if execution_status(db, item) != 'PROGRAMADA' or item.revision != payload.revision:
        raise HTTPException(409, 'Execução iniciada, cancelada ou alterada')
    if payload.template_id != item.template_id or payload.template_revision != plan.data['template_revision']:
        raise HTTPException(422, 'O percurso da execução não pode ser substituído')
    if payload.date < today():
        raise HTTPException(422, 'Não é possível reagendar em data passada')
    snapshot = deepcopy(plan.data)
    start, end = check_conflicts(db, payload, snapshot, item.id)
    # Lock the plan through an atomic update; trip creation claims the same row.
    claimed = db.execute(update(RoutePlan).where(RoutePlan.id == plan.id,
        RoutePlan.data['trip_id'].as_integer().is_(None), RoutePlan.revision == plan.revision,
        RoutePlan.status == 'CONFIRMADO').values(data={**snapshot, 'driver_id': payload.driver_id,
        'vehicle_id': payload.vehicle_id, 'execution_date': payload.date.isoformat(), 'execution_notes': payload.notes,
        'departure_time': payload.departure_time.strftime('%H:%M') if payload.departure_time else None},
        revision=plan.revision+1), execution_options={'synchronize_session': False})
    changed = db.execute(update(RouteExecution).where(RouteExecution.id == id, RouteExecution.revision == payload.revision,
        RouteExecution.status == 'PROGRAMADA').values(starts_at=start, ends_at=end,
        driver_id=payload.driver_id, vehicle_id=payload.vehicle_id, notes=payload.notes,
        departure_time=payload.departure_time.strftime('%H:%M') if payload.departure_time else None,
        revision=payload.revision+1), execution_options={'synchronize_session': False})
    if claimed.rowcount != 1 or changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, 'Programação alterada ou iniciada. Recarregue')
    db.commit()
    db.refresh(item)
    db.refresh(plan)
    return execution_output(db, item)


@router.post('/route-executions/{id}/cancel', dependencies=[Depends(require_admin)])
def cancel(id: int, payload: RevisionInput, db: Session = Depends(get_db)):
    item = load(db, RouteExecution, id)
    plan = load(db, RoutePlan, item.plan_id)
    if execution_status(db, item) != 'PROGRAMADA' or item.revision != payload.revision:
        raise HTTPException(409, 'Somente execuções ainda não iniciadas podem ser canceladas')
    result = execution_output(db, item)
    if not remove_unstarted_execution(db, item):
        raise HTTPException(409, 'Viagem ja iniciada. A programacao nao pode ser excluida')
    db.commit()
    return {**result, 'status': 'CANCELADA'}
