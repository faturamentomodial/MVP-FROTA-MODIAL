from datetime import date, datetime, time, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.api.dependencies import require_admin
from app.core.database import get_db
from app.services.operations import snapshot
from app.services.route_scheduling import LOCAL

router = APIRouter(prefix='/operations', tags=['Central de Operações'], dependencies=[Depends(require_admin)])


@router.get('')
def central(start: date | None = None, end: date | None = None,
            driver_id: int | None = Query(None, gt=0), vehicle_id: int | None = Query(None, gt=0),
            route_id: str | None = Query(None, pattern=r'^(plano|viagem)-[1-9][0-9]*$'),
            status: str | None = Query(None, pattern=r'^(PROGRAMADA|EM_ANDAMENTO|FINALIZADA|CANCELADA)$'),
            situation: str | None = Query(None, pattern=r'^(DISPONIVEL|EM_VIAGEM|SEM_COMUNICACAO|INATIVO|ATENCAO)$'),
            db: Session = Depends(get_db)):
    today = datetime.now(LOCAL).date()
    first, last = start or today, end or start or today
    if last < first or (last-first).days > 92:
        raise HTTPException(422, 'Informe um período de até 93 dias, com início anterior ao fim.')
    return snapshot(db, datetime.combine(first, time.min, LOCAL),
                    datetime.combine(last + timedelta(days=1), time.min, LOCAL),
                    driver_id, vehicle_id, route_id, status, include_active=start is None and end is None, situation=situation)
