"""Pin production release gates without restarting the current application."""
import json
from pathlib import Path
import subprocess

OUT = Path(__file__).resolve().parent
manifest = json.loads((OUT/'backup-producao.json').read_text())
REMOTE = r'''
import json, os, pathlib, subprocess, sys, tarfile
os.umask(0o077)
root = pathlib.Path.home()/'modial-frota'
folder = pathlib.Path(sys.argv[1])
manifest = json.loads((folder/'manifest.json').read_text())
release = manifest['previous_image']
with tarfile.open(folder/'previous-image.tar') as archive:
    assert 'manifest.json' in archive.getnames()
target = root/'.env'
gates = dict(TRACKING_SYNC_ENABLED='false', SANKHYA_WEIGHT_FIELD='',
    SANKHYA_WEIGHT_UNIT='',SANKHYA_VOLUME_FIELD='',SANKHYA_VOLUME_UNIT='')
lines = [line for line in target.read_text().splitlines() if line.partition('=')[0].strip() not in gates]
replacement = root/'.env.etapa6.next'
replacement.write_text('\n'.join(lines)+'\n'+''.join(k+'='+v+'\n' for k,v in gates.items()))
replacement.chmod(0o600)
replacement.replace(target)
# The old image's default CMD runs alembic and cannot recognize new revisions.
# Application rollback therefore starts uvicorn directly and retains the schema.
override = folder/'rollback.compose.yml'
override.write_text('services:\n  app:\n    command: ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]\n')
base = ['sudo','env','APP_IMAGE='+release,'docker','compose','--project-directory',str(root),
    '--env-file',str(folder/'.env'),'-f',str(folder/'docker-compose.oracle.yml'),'-f',str(override)]
subprocess.run(base+['config','--quiet'],check=True)
subprocess.run(['sudo','docker','run','--rm','--network','none','--entrypoint','python',release,
    '-c','import uvicorn; import app.main; assert app.main.app'],check=True,capture_output=True)
result = dict(collector_enabled=False, automatic_history_enabled=False,
    cargo_fields_and_units_unset=True, running_application_restarted=False,
    previous_image_archive_verified=True, rollback_compose_valid=True,
    previous_image_application_import=True,
    rollback_command=base+['up','-d','--no-deps','--wait','--wait-timeout','120','app'],
    database_restore_or_downgrade=False)
(folder/'rollback-manifest.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
'''
response = subprocess.run(['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
    'ubuntu@168.75.67.111','python3 - '+manifest['configuration_path']],
    input=REMOTE,text=True,capture_output=True,timeout=90,check=True)
result = json.loads(response.stdout)
(OUT/'isolamento-rollback.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
print(json.dumps(result,indent=2))
