"""Non-destructive smoke checks using existing users; never prints tokens or data.

One tracking request and one existing invoice lookup. No synthetic production data.
"""
from datetime import UTC, datetime
import json
from pathlib import Path
import subprocess
from urllib.request import urlopen

OUT=Path(__file__).resolve().parent
EXPECTED='d67ce4def5bfb4c91d34c70570241cee35ebbd52'
INNER=r'''
from datetime import UTC, datetime, timedelta
import json
import jwt
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from sqlalchemy import text
from app.core.config import settings
from app.core.database import engine

assert settings.tracking_sync_enabled is False
assert all(getattr(settings,key) is None for key in ('sankhya_weight_field','sankhya_weight_unit','sankhya_volume_field','sankhya_volume_unit'))
result=dict(checks=[], roles={}, collector_enabled=False, cargo_mapping_enabled=False,
    synthetic_records_created=False, temporary_tokens='existing active accounts, five minutes, memory only',
    login_password_flow='not exercised: no user password requested or changed')
with engine.connect() as db:
    db.execute(text('SET TRANSACTION READ ONLY'))
    db.execute(text("SET LOCAL statement_timeout='5s'"))
    users=db.execute(text('SELECT DISTINCT ON (role) id, role::text FROM users WHERE ativo ORDER BY role,id')).all()
    vehicle=db.execute(text('SELECT id FROM vehicles WHERE ativo ORDER BY id LIMIT 1')).scalar()
    trip=db.execute(text('SELECT id FROM trips ORDER BY id DESC LIMIT 1')).scalar()
    checklist=db.execute(text('SELECT id FROM checklists ORDER BY id DESC LIMIT 1')).scalar()
    invoice=db.execute(text("SELECT data->'invoices'->0->>'number' FROM route_plans WHERE data->'invoices'->0->>'external_id' IS NOT NULL ORDER BY id DESC LIMIT 1")).scalar()
    result['migration']=db.execute(text('SELECT version_num FROM alembic_version')).scalar()
    db.rollback()
assert result['migration']=='20261229_0026'
tokens={role:jwt.encode(dict(sub=str(uid),role=role,exp=datetime.now(UTC)+timedelta(minutes=5)),settings.secret_key,algorithm='HS256') for uid,role in users}
today=datetime.now(ZoneInfo('America/Sao_Paulo')).date().isoformat()
def request(label,path,role=None,expected=200,body=None):
    headers={'Authorization':'Bearer '+tokens[role]} if role else {}
    if body is not None: headers['Content-Type']='application/json'
    req=Request('http://127.0.0.1:8080'+path,headers=headers,data=body)
    try:
        with urlopen(req,timeout=35) as response:
            code=response.status
            payload=json.loads(response.read())
    except HTTPError as exc:
        code=exc.code;payload=None
    result['checks'].append(dict(module=label,role=role or 'anonymous',status=code,expected=expected,passed=code==expected))
    return payload
request('unauthenticated financial access','/api/costs',expected=401)
request('login input validation','/api/auth/login',expected=422,body=b'{}')
for role in ('MASTER','ADMIN','MOTORISTA','COMPRAS'):
    result['roles'][role]='available' if role in tokens else 'no active account; no account created'
    if role not in tokens: continue
    profile=request('authenticated profile','/api/auth/me',role)
    assert profile and profile['role']==role
    financial=200 if role in ('MASTER','ADMIN') else 403
    request('financial permissions','/api/costs?start='+today+'&end='+today,role,financial)
    request('operations permissions','/api/operations?start='+today+'&end='+today,role,financial)
    request('route planning permissions','/api/route-plans?limit=1',role,403 if role=='MOTORISTA' else 200)
admin='MASTER' if 'MASTER' in tokens else 'ADMIN'
for label,path in (
    ('Dashboard','/api/dashboard?date_from='+today+'T00:00:00-03:00&date_to='+today+'T23:59:59-03:00'),
    ('Roteirizador providers','/api/route-plans/providers'),
    ('Rotas estabelecidas','/api/route-templates?limit=1'),
    ('Viagens','/api/trips?page_size=1'),
    ('Coletas','/api/pickups'),
    ('Tarefas','/api/tasks?limit=1'),
    ('Checklist items','/api/checklist-items'),
    ('Ocorrencias','/api/occurrences?page_size=1')):
    request(label,path,admin)
if vehicle:request('Manutencao',f'/api/vehicles/{vehicle}/maintenance?page_size=1',admin)
if trip:request('Entregas',f'/api/trips/{trip}/deliveries',admin)
if checklist:request('Checklist operacional',f'/api/checklists/{checklist}',admin)
fleet=request('Rastreamento','/api/tracking',admin)
if fleet:
    result['tracking']=dict(provider_ready=fleet['provider_ready'], vehicles=len(fleet['items']),
        positions_with_original_timestamp=sum(bool(i['position'] and i['position']['recorded_at']) for i in fleet['items']),
        stale_marked=sum(i['status']=='SEM_COMUNICACAO' for i in fleet['items']))
if invoice and invoice.isdecimal():
    payload=request('Sankhya existing fiscal query','/api/route-plans/invoice-lookup?'+urlencode({'number':invoice}),admin)
    if payload:
        result['sankhya']=dict(invoices_returned=len(payload['invoices']),
            cargo_unknown=all(i.get('weight_kg') is None and i.get('volume_m3') is None for i in payload['invoices']))
else:result['sankhya']={'status':'no existing invoice sample; not called'}
if 'MOTORISTA' in tokens:
    request('Motorista own current trip','/api/trips/current','MOTORISTA')
    request('Motorista own tasks','/api/tasks/mine?limit=1','MOTORISTA')
    request('Motorista tracking forbidden','/api/tracking','MOTORISTA',403)
if 'COMPRAS' in tokens:
    request('Compras tasks','/api/tasks?limit=1','COMPRAS')
    request('Compras checklist administration forbidden','/api/checklist-items','COMPRAS',403)
result['passed']=all(c['passed'] for c in result['checks'])
print(json.dumps(result))
'''
REMOTE=r'''
import json, pathlib, re, subprocess, sys
expected=sys.argv[1]
root=pathlib.Path.home()/'modial-frota'
image=(root/'.release.env').read_text().strip().split('=',1)[1]
assert image=='modial-frota:'+expected, 'Expected release not active'
containers=json.loads(subprocess.run(['sudo','docker','inspect','modial-frota-app-1','modial-frota-db-1','modial-frota-caddy-1'],capture_output=True,text=True,check=True).stdout)
result=dict(image=image,services=[dict(name=c['Name'],image=c['Config']['Image'],status=c['State']['Status'],health=c['State'].get('Health',{}).get('Status')) for c in containers])
script=sys.stdin.read()
response=subprocess.run(['sudo','docker','exec','-i','modial-frota-app-1','python','-'],input=script,capture_output=True,text=True,timeout=200)
if response.returncode:raise RuntimeError('Smoke runner failed; no raw payload logged')
result['smoke']=json.loads(response.stdout)
logs=subprocess.run(['sudo','docker','logs','--tail','400','modial-frota-app-1'],capture_output=True,text=True,check=True)
content=logs.stdout+logs.stderr
result['logs']=dict(lines_inspected=len(content.splitlines()), critical_lines=len(re.findall(r'(?im)^.*(?:ERROR|CRITICAL|Traceback).*$',content)),
    applied_migrations=re.findall(r'Running upgrade ([0-9_]+) -> ([0-9_]+)',content),
    startup_complete='Application startup complete' in content)
print(json.dumps(result))
'''
if __name__=='__main__':
    # A single Python bootstrap passes the inner script without shell quoting.
    bootstrap=REMOTE.replace('script=sys.stdin.read()', 'script='+repr(INNER))
    response=subprocess.run(['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
        'ubuntu@168.75.67.111','python3 - '+EXPECTED],input=bootstrap,text=True,capture_output=True,timeout=240)
    if response.returncode:
        raise RuntimeError('Production smoke stopped: '+response.stderr[-1000:])
    result=json.loads(response.stdout)
    with urlopen('https://modialfrotas.com.br/health',timeout=15) as response:
        result['public_health']=dict(status=response.status,payload=json.loads(response.read()))
    with urlopen('https://modialfrotas.com.br/',timeout=15) as response:
        html=response.read().decode()
        result['public_frontend']=dict(status=response.status,spa_root_present='id="root"' in html)
    result['checked_at']=datetime.now(UTC).isoformat()
    (OUT/'homologacao-producao.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result,indent=2))
