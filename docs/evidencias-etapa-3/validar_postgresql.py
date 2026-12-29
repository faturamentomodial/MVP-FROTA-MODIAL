"""Disposable PostgreSQL only: migrations and concurrent financial API writes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
PG=Path(tempfile.gettempdir())/'modial-central-v2-baseline/pgsql/bin'
PORT=55444
TEST=Path(tempfile.mkdtemp(prefix='modial-etapa3-pg-'))
DATA=TEST/'data'
FLAGS={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
name='etapa3_'+uuid4().hex[:8]
result={'checks':{},'port':PORT,'cluster':str(DATA)}
env=os.environ.copy()
env.update(DATABASE_URL=f'postgresql+psycopg://etapa3@127.0.0.1:{PORT}/{name}',
    ENVIRONMENT='test',SECRET_KEY='isolated-postgres-etapa-three-test-only-123456',TRACKING_SYNC_ENABLED='false',
    POSITRON_LOGIN='',POSITRON_PASSWORD='',SANKHYA_CLIENT_ID='',SANKHYA_CLIENT_SECRET='',SANKHYA_TOKEN='',GEOAPIFY_API_KEY='')

def command(args):
    with open(OUT/'postgresql.log','a',encoding='utf8') as log:
        response=subprocess.run(args,cwd=ROOT/'backend',env=env,stdout=log,stderr=log,timeout=90,**FLAGS)
    if response.returncode: raise RuntimeError(f'PostgreSQL command failed: {args[0]}')

started=False
try:
    command([str(PG/'initdb.exe'),'-D',str(DATA),'-U','etapa3','-A','trust','--encoding=UTF8','--locale=C'])
    command([str(PG/'pg_ctl.exe'),'-D',str(DATA),'-l',str(TEST/'server.log'),'-o',f'-p {PORT} -h 127.0.0.1','-w','start']);started=True
    import psycopg
    with psycopg.connect(f'host=127.0.0.1 port={PORT} user=etapa3 dbname=postgres',autocommit=True) as db:
        db.execute(psycopg.sql.SQL('CREATE DATABASE {}').format(psycopg.sql.Identifier(name)))
    os.environ.update(env);sys.path.insert(0,str(ROOT/'backend'));os.chdir(ROOT/'backend')
    from alembic import command as alembic
    from alembic.config import Config
    from sqlalchemy import inspect, text, select
    from fastapi import HTTPException
    from app.core.database import engine,SessionLocal,Base
    from app.models import Vehicle,User,Driver,Trip,AuditLog
    from app.models.enums import UserRole
    from app.models.route_plans import RoutePlan
    from app.models.costs import CostBudget,TripExpense
    from app.api.costs import save_budget,create_expense,edit_expense,BudgetInput,ExpenseInput
    config=Config(str(ROOT/'backend/alembic.ini'))
    alembic.upgrade(config,'20261228_0025')
    # Recreate the actual prior schema: legacy initial migration uses current metadata.
    with engine.begin() as db:
        db.execute(text('DROP TABLE trip_expenses'));db.execute(text('DROP TABLE cost_budgets'))
    with SessionLocal() as db:
        user=User(nome='Teste',email='test@example.invalid',senha_hash='unused',role=UserRole.ADMIN)
        db.add(user);db.flush()
        vehicle=Vehicle(placa='TST3A01',marca='VW',modelo='Teste',tipo='Bau',km_atual=1234,average_km_l=5)
        driver=Driver(nome='Teste',user_id=user.id)
        db.add_all([vehicle,driver]);db.flush()
        trip=Trip(driver_id=driver.id,vehicle_id=vehicle.id,km_inicial=1234)
        plan=RoutePlan(created_by=user.id,data={'name':'Teste','vehicle_id':vehicle.id,'result':{'distance':100000}})
        db.add_all([trip,plan]);db.commit();pid=plan.id;tid=trip.id;uid=user.id
    alembic.upgrade(config,'head')
    with engine.connect() as db:
        assert db.scalar(text('SELECT version_num FROM alembic_version'))=='20261229_0026'
        result['version']=db.scalar(text('SHOW server_version'))
        for table in Base.metadata.tables.values():
            assert set(table.columns.keys())<={c['name'] for c in inspect(db).get_columns(table.name)}
        assert db.scalar(text('SELECT km_atual FROM vehicles'))==1234
    result['checks']['upgrade_existing_data_and_schema']='passed'

    def compete(action):
        barrier=Barrier(2)
        def worker(_):
            with SessionLocal() as db:
                user=db.get(User,uid);barrier.wait(timeout=15)
                try: action(db,user);return 200
                except HTTPException as error: db.rollback();return error.status_code
        with ThreadPoolExecutor(max_workers=2) as pool: values=list(pool.map(worker,range(2)))
        assert sorted(values)==[200,409],values
        return values

    payload=BudgetInput(revision=0,plan_revision=0,fuel_price='6',reason='Teste concorrente')
    result['checks']['concurrent_budget_creation']=compete(lambda db,u:save_budget(pid,payload,db,u))
    with SessionLocal() as db:
        row=db.scalar(select(CostBudget));original=row.original
        assert row.revision==1 and row.current['total']=='120.00'
    payload=BudgetInput(revision=1,plan_revision=0,fuel_price='7',reason='Ajuste concorrente')
    result['checks']['concurrent_budget_update']=compete(lambda db,u:save_budget(pid,payload,db,u))
    expense=ExpenseInput(request_key='pg-duplicate-key',category='PEDAGIO',amount='19.99',description='Teste concorrente')
    result['checks']['concurrent_duplicate_expense']=compete(lambda db,u:create_expense(tid,expense,db,u))
    with SessionLocal() as db: eid=db.scalar(select(TripExpense.id))
    expense=ExpenseInput(request_key='pg-duplicate-key',revision=0,category='PEDAGIO',amount='29.99',description='Ajuste concorrente')
    result['checks']['concurrent_expense_update']=compete(lambda db,u:edit_expense(eid,expense,db,u))
    with SessionLocal() as db:
        assert db.scalar(select(CostBudget)).original==original
        assert db.scalar(select(TripExpense)).amount==__import__('decimal').Decimal('29.99')
        assert len(list(db.scalars(select(AuditLog))))==4
    result['checks']['history_precision_atomic_audit']='passed'
    alembic.downgrade(config,'20261228_0025');alembic.upgrade(config,'head')
    with engine.connect() as db: assert db.scalar(text('SELECT km_atual FROM vehicles'))==1234
    result['checks']['roundtrip_preserves_prior_data']='passed'
    # A clean installation, independently of the populated upgrade path.
    fresh=name+'_fresh'
    with psycopg.connect(f'host=127.0.0.1 port={PORT} user=etapa3 dbname=postgres',autocommit=True) as db:
        db.execute(psycopg.sql.SQL('CREATE DATABASE {}').format(psycopg.sql.Identifier(fresh)))
    from app.core.config import settings
    settings.database_url=f'postgresql+psycopg://etapa3@127.0.0.1:{PORT}/{fresh}'
    alembic.upgrade(config,'head')
    result['checks']['fresh_install']='passed'
finally:
    if started:
        if 'engine' in globals(): engine.dispose()
        command([str(PG/'pg_ctl.exe'),'-D',str(DATA),'-m','fast','-w','stop'])
        result['cluster_stopped']=True
    (OUT/'postgresql.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result,indent=2))
