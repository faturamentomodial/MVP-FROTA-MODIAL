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
PORT=55445
TEST=Path(tempfile.mkdtemp(prefix='modial-etapa4-pg-'))
DATA=TEST/'data'
FLAGS={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
name='etapa4_'+uuid4().hex[:8]
result={'checks':{},'port':PORT,'cluster':str(DATA),'main_reference':'07b58c2403a86c02dac7d46a6b0c6508ee0e9e13'}
env=os.environ.copy()
env.update(DATABASE_URL=f'postgresql+psycopg://etapa4@127.0.0.1:{PORT}/{name}',
    ENVIRONMENT='test',SECRET_KEY='isolated-postgres-etapa-three-test-only-123456',TRACKING_SYNC_ENABLED='false',
    POSITRON_LOGIN='',POSITRON_PASSWORD='',SANKHYA_CLIENT_ID='',SANKHYA_CLIENT_SECRET='',SANKHYA_TOKEN='',GEOAPIFY_API_KEY='')

def command(args, cwd=None):
    with open(OUT/'postgresql.log','a',encoding='utf8') as log:
        response=subprocess.run(args,cwd=cwd or ROOT/'backend',env=env,stdout=log,stderr=log,timeout=90,**FLAGS)
    if response.returncode: raise RuntimeError(f'PostgreSQL command failed: {args[0]}')

started=False
try:
    command([str(PG/'initdb.exe'),'-D',str(DATA),'-U','etapa4','-A','trust','--encoding=UTF8','--locale=C'])
    command([str(PG/'pg_ctl.exe'),'-D',str(DATA),'-l',str(TEST/'server.log'),'-o',f'-p {PORT} -h 127.0.0.1','-w','start']);started=True
    import psycopg
    with psycopg.connect(f'host=127.0.0.1 port={PORT} user=etapa4 dbname=postgres',autocommit=True) as db:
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
    # Build the genuine prior schema with code from local main, not current metadata.
    import io, tarfile
    legacy=TEST/'legacy';legacy.mkdir()
    archive=subprocess.run(['git','archive','main','backend'],cwd=ROOT,capture_output=True,check=True,**FLAGS)
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as bundle:
        bundle.extractall(legacy,filter='data')
    command([sys.executable,'-m','alembic','upgrade','head'],cwd=legacy/'backend')
    seed="""from app.core.database import SessionLocal
from app.models import Vehicle,User,Driver,Trip,TripInvoice
from app.models.enums import UserRole
from app.models.route_plans import RoutePlan
with SessionLocal() as db:
 u=User(nome='Hist?rico anterior',email='legacy@example.invalid',senha_hash='unused',role=UserRole.MOTORISTA)
 db.add(u);db.flush()
 d=Driver(nome='Hist?rico anterior',user_id=u.id)
 v=Vehicle(placa='OLD4A01',marca='VW',modelo='Legado',tipo='Bau',km_atual=4321)
 db.add_all([d,v]);db.flush()
 t=Trip(driver_id=d.id,vehicle_id=v.id,km_inicial=4000,km_final=4321,km_percorrido=321,status='FINALIZADA')
 db.add(t);db.flush()
 db.add(TripInvoice(trip_id=t.id,numero_nota='LEGACY-123',volumes=3,status='ENTREGUE'))
 db.add(RoutePlan(created_by=u.id,data={'name':'Planejamento hist?rico','trip_id':t.id,'vehicle_id':v.id}))
 db.commit()
"""
    command([sys.executable,'-c',seed],cwd=legacy/'backend')
    alembic.upgrade(config,'head')
    with engine.connect() as db:
        assert db.scalar(text("SELECT version_num FROM alembic_version"))=='20261229_0026'
        assert db.scalar(text("SELECT km_atual FROM vehicles WHERE placa='OLD4A01'"))==4321
        assert db.scalar(text("SELECT max_weight_kg FROM vehicles WHERE placa='OLD4A01'")) is None
        assert db.scalar(text("SELECT volumes FROM trip_invoices WHERE numero_nota='LEGACY-123'"))==3
    result['checks']['upgrade_from_actual_main_schema_with_history']='passed'
    # Verify old code can still read old data on the additive V2 schema.
    command([sys.executable,'-c',"from app.core.database import SessionLocal; from app.models import Vehicle; from sqlalchemy import select; db=SessionLocal(); assert db.scalar(select(Vehicle).where(Vehicle.placa=='OLD4A01')).km_atual==4321; db.close()"],cwd=legacy/'backend')
    result['checks']['previous_application_reads_additive_schema']='passed'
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
        assert db.scalar(text('SELECT km_atual FROM vehicles WHERE placa=\'TST3A01\''))==1234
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
    # Exercise an actual custom-format dump/restore before any destructive roundtrip.
    backup=TEST/'backup.dump'
    connection=f'host=127.0.0.1 port={PORT} user=etapa4 dbname={name}'
    command([str(PG/'pg_dump.exe'),'--format=custom','--file='+str(backup),'--dbname='+connection])
    restored=name+'_restore'
    with psycopg.connect(f'host=127.0.0.1 port={PORT} user=etapa4 dbname=postgres',autocommit=True) as db:
        db.execute(psycopg.sql.SQL('CREATE DATABASE {}').format(psycopg.sql.Identifier(restored)))
    command([str(PG/'pg_restore.exe'),'--exit-on-error','--no-owner','--dbname='+connection.replace(name,restored),str(backup)])
    with psycopg.connect(connection.replace(name,restored)) as db:
        assert db.execute('SELECT amount FROM trip_expenses').fetchone()[0]==__import__('decimal').Decimal('29.99')
        assert db.execute('SELECT count(*) FROM audit_logs').fetchone()[0]==4
        assert db.execute("SELECT km_atual FROM vehicles WHERE placa='OLD4A01'").fetchone()[0]==4321
        assert db.execute('SELECT original FROM cost_budgets').fetchone()[0]==original
    result['checks']['custom_dump_restore_financial_history']='passed'
    result['backup_bytes']=backup.stat().st_size
    alembic.downgrade(config,'20261112_0023');alembic.upgrade(config,'head')
    with engine.connect() as db: assert db.scalar(text('SELECT km_atual FROM vehicles WHERE placa=\'TST3A01\''))==1234
    result['checks']['roundtrip_preserves_prior_data']='passed'
    # A clean installation, independently of the populated upgrade path.
    fresh=name+'_fresh'
    with psycopg.connect(f'host=127.0.0.1 port={PORT} user=etapa4 dbname=postgres',autocommit=True) as db:
        db.execute(psycopg.sql.SQL('CREATE DATABASE {}').format(psycopg.sql.Identifier(fresh)))
    from app.core.config import settings
    settings.database_url=f'postgresql+psycopg://etapa4@127.0.0.1:{PORT}/{fresh}'
    alembic.upgrade(config,'head')
    result['checks']['fresh_install']='passed'
    result['completed']=True
finally:
    if started:
        if 'engine' in globals(): engine.dispose()
        command([str(PG/'pg_ctl.exe'),'-D',str(DATA),'-m','fast','-w','stop'])
        result['cluster_stopped']=True
    (OUT/'postgresql.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result,indent=2))
