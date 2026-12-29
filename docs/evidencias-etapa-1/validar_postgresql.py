"""Isolated PostgreSQL 16 validation. Run from backend; loopback 55441 only.

Cluster must have the test-only role etapa1 (trust on loopback). No deployed URL
is consumed. Creates a uniquely named test database; never drops other databases.
"""
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(Path.cwd()))
worker=len(sys.argv)>1
if not worker:
    import psycopg
    name='etapa1_'+uuid4().hex[:10]
    with psycopg.connect('host=127.0.0.1 port=55441 user=etapa1 dbname=postgres',autocommit=True) as db:
        db.execute(psycopg.sql.SQL('CREATE DATABASE {}').format(psycopg.sql.Identifier(name)))
    os.environ['DATABASE_URL']=f'postgresql+psycopg://etapa1@127.0.0.1:55441/{name}'
else:
    assert os.environ['DATABASE_URL'].startswith('postgresql+psycopg://etapa1@127.0.0.1:55441/etapa1_')
os.environ.update(ENVIRONMENT='test',SECRET_KEY='isolated-stage-one-test-only-key-123456',
    POSITRON_LOGIN='offline-test',POSITRON_PASSWORD='offline-test',GEOAPIFY_API_KEY='',
    SANKHYA_CLIENT_ID='',SANKHYA_CLIENT_SECRET='',SANKHYA_TOKEN='',TRACKING_SYNC_ENABLED='false')
from sqlalchemy import event, func, inspect, select, text
from app.core.database import Base, SessionLocal, engine
from app.models import Driver, Trip, TripInvoice, User, Vehicle
from app.models.enums import UserRole, TripStatus
from app.models.entities import VehicleTracking, TrackingPositionRecord
from app.models.tracking_sync import TrackingSyncState
from app.services import tracking
from app.services.operations import snapshot
from app.services.realtime import RealtimeVersion

POINT=datetime(2026,12,28,12,tzinfo=UTC)
if worker:
    mode=sys.argv[1]
    if mode=='guard':
        with SessionLocal() as db:
            with tracking.integration_guard(db) as acquired:print(json.dumps({'acquired':acquired}),flush=True)
    elif mode=='persist':
        with SessionLocal() as db:
            link=db.get(VehicleTracking,1)
            positions=[tracking.TrackingPosition(tracker_id='123',latitude=-23,longitude=-46,
                recorded_at=POINT-timedelta(seconds=i)) for i in range(100)]
            print(json.dumps({'inserted':tracking.persist_positions(db,positions,{'123':link})}),flush=True)
    elif mode=='budget':
        waits=[]
        tracking.utcnow=lambda:POINT
        tracking.sleep=waits.append
        tracking.reserve_request_slot()
        print(json.dumps({'waits':waits}),flush=True)
    elif mode=='sync':
        def remote():
            with open(sys.argv[2],'a') as file:file.write('provider-call\n')
            time.sleep(1)
            return [tracking.TrackingPosition(tracker_id='123',latitude=-23,longitude=-46,recorded_at=POINT)]
        tracking.provider.positions=remote
        tracking.collect_once.__globals__['settings'].tracking_sync_enabled=True
        tracking.collect_once()
    sys.exit(0)

from alembic import command
from alembic.config import Config
config=Config('alembic.ini')
result={'database':name,'address':'127.0.0.1:55441','checks':{}}
command.upgrade(config,'head')
with engine.connect() as db:
    assert db.scalar(text('SELECT version_num FROM alembic_version'))=='20261228_0024'
    result['server_version']=db.scalar(text('SHOW server_version'))
    for name_,table in Base.metadata.tables.items():
        assert set(table.columns.keys()) <= {c['name'] for c in inspect(db).get_columns(name_)},name_
result['checks']['fresh_install']='passed'
with SessionLocal() as db:
    user=User(nome='Teste isolado',email='test@example.invalid',senha_hash='not-used',role=UserRole.MOTORISTA)
    admin=User(nome='Admin isolado',email='admin@example.invalid',senha_hash='not-used',role=UserRole.ADMIN)
    db.add_all([user,admin]);db.flush()
    db.add_all([Driver(nome='Motorista teste',user_id=user.id),Vehicle(placa='TST1A00',marca='VW',modelo='Teste',tipo='Baú',km_atual=1234)])
    db.commit()
command.upgrade(config,'head')
command.downgrade(config,'20261112_0023')
with engine.connect() as db:
    assert not inspect(db).has_table('tracking_sync_state')
    assert db.scalar(text('SELECT km_atual FROM vehicles WHERE id=1'))==1234
command.upgrade(config,'head')
with engine.connect() as db:assert db.scalar(text('SELECT km_atual FROM vehicles WHERE id=1'))==1234
result['checks']['previous_revision_upgrade_downgrade_preserves_vehicle']='passed'
with SessionLocal() as db:
    db.add(VehicleTracking(vehicle_id=1,tracker_id='123'));db.commit()
    with tracking.integration_guard(db) as acquired:
        assert acquired
        output=subprocess.check_output([sys.executable,__file__,'guard'],text=True)
        assert json.loads(output)['acquired'] is False
    output=subprocess.check_output([sys.executable,__file__,'guard'],text=True)
    assert json.loads(output)['acquired'] is True
result['checks']['cross_process_exclusion_and_release']='passed'
# Two actual independent processes race for the same provider poll.
marker=OUT/'provider-calls-test.txt'
if marker.exists():marker.unlink()  # exact test artifact, no recursive operation
workers=[subprocess.Popen([sys.executable,__file__,'sync',str(marker)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for _ in range(2)]
for p in workers:
    out,err=p.communicate(timeout=30)
    assert p.returncode==0,(out,err)
assert marker.read_text().splitlines()==['provider-call']
result['checks']['concurrent_process_collectors_one_call']='passed'
workers=[subprocess.Popen([sys.executable,__file__,'persist'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for _ in range(2)]
counts=[]
for p in workers:
    out,err=p.communicate(timeout=30)
    assert p.returncode==0,(out,err)
    counts.append(json.loads(out)['inserted'])
with SessionLocal() as db:assert db.scalar(select(func.count()).select_from(TrackingPositionRecord))==100
assert sum(counts)==99  # first GPS already stored by collector
result['checks']['concurrent_upsert_unique_positions']='passed'
# Terminating the owning process must release the advisory lock automatically.
code="""import os,sys,time;sys.path.insert(0,os.getcwd());from app.core.database import SessionLocal;from app.services.tracking import integration_guard
with SessionLocal() as db:
 with integration_guard(db) as acquired:
  print(acquired,flush=True);time.sleep(30)
"""
p=subprocess.Popen([sys.executable,'-c',code],stdout=subprocess.PIPE,text=True)
assert p.stdout.readline().strip()=='True'
p.terminate();p.wait(timeout=10)
output=subprocess.check_output([sys.executable,__file__,'guard'],text=True)
assert json.loads(output)['acquired'] is True
result['checks']['crashed_process_lock_release']='passed'
with SessionLocal() as db:
    db.get(TrackingSyncState,'POSITRON').next_request_at=None;db.commit()
workers=[subprocess.Popen([sys.executable,__file__,'budget'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for _ in range(2)]
waits=[]
for p in workers:
    out,err=p.communicate(timeout=30)
    assert p.returncode==0,(out,err)
    waits.extend(json.loads(out)['waits'])
assert sorted(waits)==[0,1],waits
original_clock=tracking.utcnow
tracking.utcnow=lambda:POINT
try:tracking.defer_requests(180)
finally:tracking.utcnow=original_clock
output=subprocess.check_output([sys.executable,__file__,'budget'],text=True)
assert json.loads(output)['waits']==[180]
result['checks']['shared_http_spacing_and_429_cooldown_across_processes']='passed'

# Representative bounded-read benchmark with 200 vehicles, 400 trips, 4000 notes,
# 10000 GPS rows. This is isolated synthetic load, never operational seed data.
now=datetime.now(UTC)
with SessionLocal() as db:
    for i in range(2,201):
        db.add(Vehicle(id=i,placa=f'T{i:06d}',marca='VW',modelo='Carga teste',tipo='Baú'))
    db.flush()
    positions=[]
    for vid in range(1,201):
        for n in range(50):positions.append(dict(vehicle_id=vid,latitude=-23,longitude=-46,recorded_at=now-timedelta(seconds=n)))
        for n in range(2):
            trip=Trip(driver_id=1,vehicle_id=vid,km_inicial=0,status=TripStatus.FINALIZADA,data_saida=now)
            db.add(trip);db.flush()
            db.add_all([TripInvoice(trip_id=trip.id,numero_nota=f'{vid}-{n}-{j}',volumes=1,position=j) for j in range(10)])
    db.execute(TrackingPositionRecord.__table__.insert(),positions);db.commit()
queries=[]
def count(*args):queries.append(args[2])
event.listen(engine,'before_cursor_execute',count)
times=[]
for i in range(20):
    queries.clear();start=time.perf_counter()
    with SessionLocal() as db:data=snapshot(db,now-timedelta(days=1),now+timedelta(days=1))
    times.append((time.perf_counter()-start)*1000)
    assert len(queries)<=14,len(queries)
assert len(data['vehicles'])==200 and len(data['routes'])==400
result['performance']={'vehicles':200,'trips':400,'invoices':4000,'gps_rows':10100,'runs':20,
    'queries_per_projection':len(queries),'median_ms':round(statistics.median(times),2),
    'p95_ms':round(sorted(times)[18],2),'max_ms':round(max(times),2),
    'response_bytes':len(json.dumps(data,default=str).encode())}
event.remove(engine,'before_cursor_execute',count)
with engine.connect() as db:
    plan=db.execute(text("EXPLAIN (ANALYZE, BUFFERS) SELECT p.* FROM tracking_positions p JOIN (SELECT vehicle_id, max(recorded_at) AS t FROM tracking_positions GROUP BY vehicle_id) last ON last.vehicle_id=p.vehicle_id AND last.t=p.recorded_at")).all()
(OUT/'postgres-explain.txt').write_text('\n'.join(row[0] for row in plan),encoding='utf-8')
result['checks']['bounded_projection_performance']='passed'
(OUT/'postgresql.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False,indent=2))
engine.dispose()
