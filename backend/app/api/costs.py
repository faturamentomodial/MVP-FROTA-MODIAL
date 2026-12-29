from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload
from app.api.dependencies import require_admin
from app.core.database import get_db
from app.models import AuditLog, Trip, User, Vehicle
from app.models.costs import CostBudget, TripExpense
from app.models.route_plans import RoutePlan
from app.services.audit import audit
from app.services import costs
from app.services.route_stops import invoice_kind
from app.services.route_scheduling import period_bounds

router = APIRouter(prefix='/costs', tags=['Controle de Custos'], dependencies=[Depends(require_admin)])
Nonnegative = Annotated[Decimal, Field(ge=0, le=999999999, max_digits=14, decimal_places=4, allow_inf_nan=False)]
Amount = Annotated[Decimal, Field(ge=0, le=999999999, max_digits=12, decimal_places=2, allow_inf_nan=False)]
Category = Literal['COMBUSTIVEL','PEDAGIO','HORAS_EXTRAS','AJUDANTES','ESTACIONAMENTO','ALIMENTACAO','OUTRAS','ABASTECIMENTO']


class BudgetInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    revision: int = Field(ge=0)
    plan_revision: int = Field(ge=0)
    distance_km: Nonnegative | None = None
    average_km_l: Nonnegative | None = None
    fuel_price: Nonnegative | None = None
    tolls: Amount = Decimal('0')
    overtime_hours: Nonnegative = Decimal('0')
    hourly_rate: Amount = Decimal('0')
    helpers: int = Field(default=0, ge=0, le=1000)
    helper_rate: Amount = Decimal('0')
    parking: Amount = Decimal('0')
    other: Amount = Decimal('0')
    reason: str = Field(min_length=3, max_length=1000)


class ExpenseInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    revision: int = Field(default=0, ge=0)
    request_key: str = Field(min_length=8, max_length=80)
    category: Category
    amount: Amount
    description: str = Field(min_length=3, max_length=1000)
    receipt: str | None = Field(default=None, max_length=1000)


def get_plan(db, plan_id):
    plan = db.get(RoutePlan, plan_id)
    if not plan:
        raise HTTPException(404, 'Planejamento não encontrado')
    return plan


def defaults(db, plan):
    vehicle = db.get(Vehicle, plan.data.get('vehicle_id')) if plan.data.get('vehicle_id') else None
    result = plan.data.get('result') or {}
    return dict(distance_km=str(costs.decimal(result['distance']) / 1000) if result.get('distance') is not None else None,
                average_km_l=str(vehicle.average_km_l) if vehicle and vehicle.average_km_l is not None else None)


@router.get('/plans/{plan_id}')
def read_budget(plan_id: int, db: Session = Depends(get_db)):
    plan = get_plan(db, plan_id)
    row = db.scalar(select(CostBudget).where(CostBudget.plan_id == plan_id))
    return dict(plan_id=plan_id, plan_revision=plan.revision, defaults=defaults(db, plan), revision=row.revision if row else 0,
                original=row.original if row else None, current=row.current if row else None)


@router.put('/plans/{plan_id}')
def save_budget(plan_id: int, payload: BudgetInput, db: Session = Depends(get_db), user: User = Depends(require_admin)):
    plan = get_plan(db, plan_id)
    if plan.data.get('deleted'):
        raise HTTPException(409, 'Planejamento excluído; orçamento histórico preservado')
    # Claim the source plan revision too: concurrent route edits cannot race a snapshot.
    if not db.execute(update(RoutePlan).where(RoutePlan.id == plan_id, RoutePlan.revision == payload.plan_revision)
                      .values(revision=RoutePlan.revision)).rowcount:
        raise HTTPException(409, 'Planejamento alterado; atualize os dados')
    values = payload.model_dump(mode='json', exclude={'revision', 'plan_revision', 'reason'})
    sources = defaults(db, plan)
    for key, value in sources.items():
        if values[key] is None:
            values[key] = value
    snapshot = costs.budget(values)
    snapshot.update(reason=payload.reason, source_plan_revision=plan.revision, sources=sources)
    row = db.scalar(select(CostBudget).where(CostBudget.plan_id == plan_id))
    before = row.current if row else None
    try:
        if row:
            if not db.execute(update(CostBudget).where(CostBudget.id == row.id, CostBudget.revision == payload.revision)
                              .values(current=snapshot, revision=CostBudget.revision+1)).rowcount:
                raise HTTPException(409, 'Orçamento alterado; atualize os dados')
        else:
            if payload.revision != 0:
                raise HTTPException(409, 'Revisão inválida')
            row = CostBudget(plan_id=plan_id, revision=1, original=snapshot, current=snapshot, created_by=user.id)
            db.add(row)
        db.flush()
        audit(db, user, 'COST_BUDGET_SAVE', 'cost_budget', row.id, dict(before=before, after=snapshot))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Orçamento criado por outro usuário; atualize')
    return dict(plan_id=plan_id, plan_revision=plan.revision, defaults=sources, revision=row.revision,
                original=row.original, current=row.current)


def expense_out(row):
    return dict(id=row.id, trip_id=row.trip_id, revision=row.revision, request_key=row.request_key,
                category=row.category, amount=costs.money(row.amount), description=row.description,
                receipt=row.receipt, created_by=row.created_by, created_at=row.created_at.isoformat(), deleted=row.deleted)


@router.post('/trips/{trip_id}/expenses', status_code=201)
def create_expense(trip_id: int, payload: ExpenseInput, db: Session = Depends(get_db), user: User = Depends(require_admin)):
    if not db.get(Trip, trip_id):
        raise HTTPException(404, 'Viagem não encontrada')
    row = TripExpense(trip_id=trip_id, created_by=user.id, **payload.model_dump(exclude={'revision'}))
    try:
        db.add(row); db.flush()
        audit(db, user, 'EXPENSE_CREATE', 'trip_expense', row.id, dict(after=expense_out(row)))
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Lançamento duplicado: chave já utilizada nesta viagem')
    return expense_out(row)


@router.put('/expenses/{expense_id}')
def edit_expense(expense_id: int, payload: ExpenseInput, db: Session = Depends(get_db), user: User = Depends(require_admin)):
    return mutate_expense(db, user, expense_id, payload.revision, payload.model_dump(exclude={'revision','request_key'}))


def mutate_expense(db, user, expense_id, revision, values):
    row = db.get(TripExpense, expense_id)
    if not row:
        raise HTTPException(404, 'Despesa não encontrada')
    before = expense_out(row)
    if not db.execute(update(TripExpense).where(TripExpense.id == expense_id, TripExpense.revision == revision,
                                               TripExpense.deleted.is_(False)).values(**values, revision=TripExpense.revision+1)).rowcount:
        raise HTTPException(409, 'Despesa alterada ou excluída; atualize os dados')
    db.refresh(row)
    audit(db, user, 'EXPENSE_DELETE' if values.get('deleted') else 'EXPENSE_UPDATE', 'trip_expense', row.id,
          dict(before=before, after=expense_out(row)))
    db.commit()
    return expense_out(row)


@router.delete('/expenses/{expense_id}')
def delete_expense(expense_id: int, revision: int = Query(ge=0), db: Session = Depends(get_db), user: User = Depends(require_admin)):
    return mutate_expense(db, user, expense_id, revision, dict(deleted=True))


@router.get('')
def overview(start: date | None = None, end: date | None = None, vehicle_id: int | None = None,
             driver_id: int | None = None, plan_id: int | None = None, trip_id: int | None = None,
             category: Category | None = None, db: Session = Depends(get_db)):
    first, last = period_bounds(start or date.min, end or date(9999, 12, 30))
    query = select(Trip).options(joinedload(Trip.vehicle), joinedload(Trip.driver), selectinload(Trip.invoices))
    if start: query = query.where(Trip.data_saida >= first)
    if end: query = query.where(Trip.data_saida < last)
    if vehicle_id: query = query.where(Trip.vehicle_id == vehicle_id)
    if driver_id: query = query.where(Trip.driver_id == driver_id)
    if trip_id: query = query.where(Trip.id == trip_id)
    if plan_id:
        query = query.where(Trip.id.in_(select(RoutePlan.data['trip_id'].as_integer()).where(RoutePlan.id == plan_id)))
    trips = list(db.scalars(query.order_by(Trip.data_saida.desc())))
    ids = [t.id for t in trips]
    plans_query = select(RoutePlan).where(RoutePlan.data['trip_id'].as_integer().in_(ids))
    if plan_id: plans_query = plans_query.where(RoutePlan.id == plan_id)
    plans = list(db.scalars(plans_query))
    expenses = list(db.scalars(select(TripExpense).where(TripExpense.trip_id.in_(ids), TripExpense.deleted.is_(False)))) if ids else []
    budgets = {b.plan_id:b for b in db.scalars(select(CostBudget).where(CostBudget.plan_id.in_([p.id for p in plans])))}
    by_trip = {p.data.get('trip_id'):p for p in plans}
    grouped = {}
    for e in expenses: grouped.setdefault(e.trip_id, []).append(e)
    rows = []
    all_included = []
    for trip in trips:
        plan = by_trip.get(trip.id); saved = budgets.get(plan.id) if plan else None
        entries = [e for e in grouped.get(trip.id, []) if not category or e.category == category]
        if category and not entries: continue
        current = saved.current if saved else None
        if current and category:
            value = current['categories'].get(category)
            current = dict(total=value)
        delivered = sum(i.status == 'ENTREGUE' and invoice_kind(plan.data if plan else {}, i) == 'ENTREGA' for i in trip.invoices)
        metrics = costs.comparison(current, entries, trip.km_percorrido, delivered)
        rows.append(dict(trip_id=trip.id, plan_id=plan.id if plan else None, route=plan.data.get('name') if plan else None,
                         vehicle=trip.vehicle.placa, vehicle_id=trip.vehicle_id, driver=trip.driver.nome, driver_id=trip.driver_id,
                         date=trip.data_saida.isoformat(), metrics=metrics, expenses=[expense_out(e) for e in entries]))
        all_included.extend(entries)
    metrics = costs.overview_metrics(rows, all_included)
    routes_query = select(RoutePlan.id, RoutePlan.data['name'].as_string())
    if plan_id: routes_query = routes_query.where(RoutePlan.id == plan_id)
    return dict(indicators=metrics, trips=rows, categories=costs.CATEGORIES,
                fuel_criterion='COMBUSTIVEL: custo de consumo apurado e informado pelo gestor. ABASTECIMENTO: desembolso excluído do custo consumido. Totais realizados são parciais.',
                routes=[dict(id=pid, name=name or '') for pid, name in db.execute(routes_query)])


@router.get('/trips/{trip_id}/audit')
def history(trip_id: int, db: Session = Depends(get_db)):
    ids = select(TripExpense.id).where(TripExpense.trip_id == trip_id)
    logs = db.scalars(select(AuditLog).where(AuditLog.entidade == 'trip_expense', AuditLog.entidade_id.in_(ids)).order_by(AuditLog.id))
    return [dict(id=l.id, action=l.acao, user_id=l.user_id, date=l.created_at.isoformat(), details=l.detalhes) for l in logs]


@router.get('/plans/{plan_id}/audit')
def budget_history(plan_id: int, db: Session = Depends(get_db)):
    ids = select(CostBudget.id).where(CostBudget.plan_id == plan_id)
    logs = db.scalars(select(AuditLog).where(AuditLog.entidade == 'cost_budget', AuditLog.entidade_id.in_(ids)).order_by(AuditLog.id))
    return [dict(id=l.id, action=l.acao, user_id=l.user_id, date=l.created_at.isoformat(), details=l.detalhes) for l in logs]
