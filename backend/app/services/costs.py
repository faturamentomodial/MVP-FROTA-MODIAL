"""The only cost calculation boundary. Monetary JSON uses decimal strings."""
from decimal import Decimal, ROUND_HALF_UP

ZERO = Decimal('0')
CATEGORIES = ('COMBUSTIVEL', 'PEDAGIO', 'HORAS_EXTRAS', 'AJUDANTES', 'ESTACIONAMENTO', 'ALIMENTACAO', 'OUTRAS', 'ABASTECIMENTO')


def has_budget(db, plan_id):
    """Both planning deletion flows must preserve financial history."""
    from sqlalchemy import select
    from app.models.costs import CostBudget
    return db.scalar(select(CostBudget.id).where(CostBudget.plan_id == plan_id)) is not None


def decimal(value):
    return Decimal(str(value)) if value is not None else None


def money(value):
    return str(value.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)) if value is not None else None


def ratio(value, divisor):
    return value / divisor if value is not None and divisor is not None and divisor > 0 else None


def budget(inputs):
    km, consumption, price = (decimal(inputs.get(k)) for k in ('distance_km', 'average_km_l', 'fuel_price'))
    liters = ratio(km, consumption)
    fuel = liters * price if liters is not None and price is not None else None
    values = dict(COMBUSTIVEL=money(fuel), PEDAGIO=money(decimal(inputs['tolls'])),
                  HORAS_EXTRAS=money(decimal(inputs['overtime_hours']) * decimal(inputs['hourly_rate'])),
                  AJUDANTES=money(decimal(inputs['helpers']) * decimal(inputs['helper_rate'])),
                  ESTACIONAMENTO=money(decimal(inputs['parking'])), OUTRAS=money(decimal(inputs['other'])))
    partial = sum((decimal(v) for v in values.values() if v is not None), ZERO)
    return dict(inputs=inputs, categories=values, liters=str(liters) if liters is not None else None,
                total=money(partial) if fuel is not None else None, known_total=money(partial), complete=fuel is not None)


def comparison(planned, expenses, km, deliveries):
    included = [e for e in expenses if not e.deleted and e.category != 'ABASTECIMENTO']
    actual = sum((e.amount for e in included), ZERO) if included else None
    expected = decimal(planned['total']) if planned else None
    difference = actual - expected if actual is not None and expected is not None else None
    return dict(planned=money(expected), actual=money(actual), difference=money(difference),
                variation_percent=money(ratio(difference * 100 if difference is not None else None, expected)),
                cost_per_km=money(ratio(actual, decimal(km))), cost_per_delivery=money(ratio(actual, decimal(deliveries))),
                actual_km=km, completed_deliveries=deliveries,
                refueling=money(sum((e.amount for e in expenses if not e.deleted and e.category == 'ABASTECIMENTO'), ZERO)),
                categories={c: money(sum((e.amount for e in included if e.category == c), ZERO)) for c in CATEGORIES if c != 'ABASTECIMENTO'},
                actual_status='PARCIAL' if included else 'SEM_LANCAMENTOS')


def overview_metrics(rows, expenses):
    """Weighted indicators; comparisons use only pairs with both known values."""
    registered = [r['metrics'] for r in rows if r['metrics']['actual'] is not None]
    measured = [m for m in registered if m['actual_km'] is not None]
    km = sum((decimal(m['actual_km']) for m in measured), ZERO)
    deliveries = sum(m['completed_deliveries'] for m in registered)
    result = comparison(None, expenses, km, deliveries)
    measured_cost = sum((decimal(m['actual']) for m in measured), ZERO)
    result['cost_per_km'] = money(ratio(measured_cost, km))
    planned = [r['metrics'] for r in rows if r['metrics']['planned'] is not None]
    pairs = [m for m in registered if m['planned'] is not None]
    expected = sum((decimal(m['planned']) for m in pairs), ZERO)
    difference = sum((decimal(m['actual']) - decimal(m['planned']) for m in pairs), ZERO)
    result.update(planned=money(sum((decimal(m['planned']) for m in planned), ZERO)) if planned else None,
                  difference=money(difference) if pairs else None,
                  variation_percent=money(ratio(difference * 100, expected)) if pairs else None,
                  comparable_trips=len(pairs), trips=len(rows), period_basis='Data de saída da viagem')
    return result
