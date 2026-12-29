"""Fresh PostgreSQL cluster, migrations and competing plan writes. No live URL."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
PG=Path(tempfile.gettempdir())/'modial-central-v2-baseline/pgsql/bin'
PORT=55443
TEST=Path(tempfile.mkdtemp(prefix='modial-etapa2-pg-'))
DATA=TEST/'data'
FLAGS={'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {}
name='etapa2_'+uuid4().hex[:8]
result={'checks':{},'port':PORT,'cluster':str(DATA)}
env=os.environ.copy()
env.update(DATABASE_URL=f'postgresql+psycopg://etapa2@127.0.0.1:{PORT}/{name}',
    ENVIRONMENT='test',SECRET_KEY='isolated-postgres-etapa-two-test-only-123456',TRACKING_SYNC_ENABLED='false',
    POSITRON_LOGIN='',POSITRON_PASSWORD='',SANKHYA_CLIENT_ID='',SANKHYA_CLIENT_SECRET='',SANKHYA_TOKEN='',GEOAPIFY_API_KEY='')

def command(args):
    with open(OUT/'postgresql.log','a',encoding='utf8') as log:
        response=subprocess.run(args,cwd=ROOT/'backend',env=env,stdout=log,stderr=log,timeout=90,**FLAGS)
    if response.returncode:raise RuntimeError(f'PostgreSQL command failed: {args[0]}')
    return ''

started=False
try:
    command([str(PG/'initdb.exe'),'-D',str(DATA),'-U','etapa2','-A','trust','--encoding=UTF8','--locale=C'])
    command([str(PG/'pg_ctl.exe'),'-D',str(DATA),'-l',str(TEST/'server.log'),'-o',f'-p {PORT} -h 127.0.0.1','-w','start']);started=True
    import psycopg
    with psycopg.connect(f'host=127.0.0.1 port={PORT} user=etapa2 dbname=postgres',autocommit=True) as db:
        db.execute(psycopg.sql.SQL('CREATE DATABASE {}').format(psycopg.sql.Identifier(name)))
    os.environ.update(env);sys.path.insert(0,str(ROOT/'backend'))
    from alembic import command as alembic
    from alembic.config import Config
    from sqlalchemy import inspect, text
    from app.core.database import engine,SessionLocal,Base
    from app.models import Vehicle,User
    from app.models.enums import UserRole
    from app.models.route_plans import RoutePlan
    config=Config(str(ROOT/'backend/alembic.ini'))
    os.chdir(ROOT/'backend')
    alembic.upgrade(config,'head')
    with engine.connect() as db:
        assert db.scalar(text('SELECT version_num FROM alembic_version'))=='20261228_0025'
        result['version']=db.scalar(text('SHOW server_version'))
        for table in Base.metadata.tables.values():
            assert set(table.columns.keys())<={c['name'] for c in inspect(db).get_columns(table.name)}
    result['checks']['fresh_install']='passed'
    alembic.downgrade(config,'20261228_0024')
    with engine.begin() as db:
        db.execute(text("INSERT INTO vehicles (placa,marca,modelo,tipo,km_atual,status,ativo,created_at,updated_at) VALUES ('TST2A01','VW','Teste','Bau',1234,'DISPONIVEL',true,now(),now())"))
    alembic.upgrade(config,'head')
    with engine.connect() as db:
        row=db.execute(text('SELECT km_atual,max_weight_kg,max_volume_m3,average_km_l,operational_restrictions FROM vehicles')).one()
        assert tuple(row)==(1234,None,None,None,None)
    result['checks']['existing_vehicle_unknown_fields_preserved']='passed'
    alembic.upgrade(config,'head')
    with SessionLocal() as db:
        vehicle=db.query(Vehicle).one();vehicle.max_weight_kg=1000;vehicle.max_volume_m3=8;vehicle.average_km_l=6
        user=User(nome='Test',email='test@example.invalid',senha_hash='unused',role=UserRole.ADMIN)
        db.add(user);db.flush();plan=RoutePlan(created_by=user.id,data={'name':'Concurrency'})
        db.add(plan);db.commit();pid=plan.id
    # Two independent writers claim the same revision. Exactly one can win.
    code="""import json
from sqlalchemy import update
from app.core.database import SessionLocal
from app.models.route_plans import RoutePlan
with SessionLocal() as db:
 result=db.execute(update(RoutePlan).where(RoutePlan.id==%d,RoutePlan.revision==0,RoutePlan.status=='RASCUNHO').values(revision=1))
 db.commit();print(json.dumps({'claimed':result.rowcount}))
""" % pid
    processes=[subprocess.Popen([sys.executable,'-c',code],cwd=ROOT/'backend',env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,**FLAGS) for _ in range(2)]
    claims=[]
    for process in processes:
        out,err=process.communicate(timeout=30)
        assert process.returncode==0,(out,err)
        claims.append(json.loads(out)['claimed'])
    assert sorted(claims)==[0,1]
    result['checks']['competing_revision_claims']=claims
    alembic.downgrade(config,'20261228_0024');alembic.upgrade(config,'head')
    with engine.connect() as db:assert db.scalar(text('SELECT km_atual FROM vehicles'))==1234
    result['checks']['migration_roundtrip_preserves_original_vehicle']='passed'
finally:
    if started:
        if 'engine' in globals():engine.dispose()
        command([str(PG/'pg_ctl.exe'),'-D',str(DATA),'-m','fast','-w','stop'])
        result['cluster_stopped']=True
    (OUT/'postgresql.json').write_text(json.dumps(result,indent=2),encoding='utf8')
print(json.dumps(result,indent=2))
