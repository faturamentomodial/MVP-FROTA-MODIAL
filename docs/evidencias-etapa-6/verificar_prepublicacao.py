"""Validate release configuration and document hygiene without exposing secrets."""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
ORIGINAL = ROOT.parent/'MVP FROTA'
def git(*args, cwd=ROOT):
    return subprocess.run(['git',*args],cwd=cwd,capture_output=True,check=True).stdout
git('diff','--check')
git('merge-base','--is-ancestor','origin/main','HEAD')
for commit in ('eec9977','b8e3ad4','4bf6542','c7f8e93','3e82769'):
    git('merge-base','--is-ancestor',commit,'HEAD')
secrets = []
for root in (ROOT, ORIGINAL):
    for path in (root/'.env',root/'backend/.env'):
        if path.exists():
            secrets.extend(v for k,v in dotenv_values(path).items()
                if v and len(v)>12 and any(p in k.upper() for p in ('SECRET','PASSWORD','TOKEN','API_KEY')))
files = [p for folder in ('evidencias-etapa-5','evidencias-etapa-6')
    for p in (ROOT/'docs'/folder).iterdir() if p.is_file()]
files += [ROOT/'docs/relatorio-etapa-5-central-logistica-v2.md',
          ROOT/'docs/relatorio-etapa-6-publicacao-central-logistica-v2.md']
for path in files:
    source = path.read_text(encoding='utf8')
    assert not any(secret in source for secret in secrets), 'Secret detected; stop publication'
    if path.suffix == '.py':
        ast.parse(source)
env=os.environ.copy()
env.update(APP_IMAGE='modial-frota:preflight', POSTGRES_PASSWORD='offline-placeholder',
    SECRET_KEY='offline-preflight-secret-with-more-than-32-characters')
for key in ('TRACKING_SYNC_ENABLED','SANKHYA_WEIGHT_FIELD','SANKHYA_WEIGHT_UNIT','SANKHYA_VOLUME_FIELD','SANKHYA_VOLUME_UNIT'):
    env.pop(key, None)
response = subprocess.run(['docker','compose','--env-file',os.devnull,'-f','docker-compose.oracle.yml',
    'config','--format','json'],cwd=ROOT,env=env,capture_output=True,text=True,check=True)
compose=json.loads(response.stdout)
app=compose['services']['app']['environment']
assert str(app['TRACKING_SYNC_ENABLED']).lower()=='false'
assert all(not app[key] for key in ('SANKHYA_WEIGHT_FIELD','SANKHYA_WEIGHT_UNIT','SANKHYA_VOLUME_FIELD','SANKHYA_VOLUME_UNIT'))
patch=git('diff','--binary',cwd=ORIGINAL)
assert hashlib.sha256(patch).hexdigest() == '76f2eb4ff6d12be7c3d09f42ef23bc04f88d664606a05457067d8ddb2a5d4547'
result=dict(diff_check='passed', main_is_ancestor=True, previous_commits_preserved=True,
    new_artifacts_secret_scan='passed', python_artifact_syntax='passed',
    oracle_compose_render='passed', collector_default=False, cargo_defaults_unset=True,
    original_branch=git('branch','--show-current',cwd=ORIGINAL).decode().strip(),
    original_patch_sha256=hashlib.sha256(patch).hexdigest(),
    original_files=git('status','--short',cwd=ORIGINAL).decode().splitlines(),
    backup_ignored=bool(git('check-ignore','storage/backups/etapa6/production.dump')))
(OUT/'prepublicacao.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
print(json.dumps(result,indent=2))
