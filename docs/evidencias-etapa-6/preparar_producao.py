"""One-shot pre-deploy backup. No deploy, provider calls or operational writes."""
import json
from pathlib import Path
import subprocess
import sys

OUT = Path(__file__).resolve().parent
REMOTE = r'''
import datetime, hashlib, json, os, pathlib, shutil, subprocess
os.umask(0o077)
root = pathlib.Path.home() / 'modial-frota'
os.chdir(root)
def run(args, **kw):
    return subprocess.run(args, check=True, **kw)
release = (root / '.release.env').read_text().strip().split('=', 1)[1]
assert release.startswith('modial-frota:')
compose = ['sudo', 'env', 'APP_IMAGE='+release, 'docker', 'compose', '-f', 'docker-compose.oracle.yml']
image = json.loads(run(['sudo','docker','image','inspect',release], capture_output=True, text=True).stdout)[0]
assert shutil.disk_usage(root).free > 2 * 1024**3, 'Insufficient backup headroom'
stamp = datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
folder = root / 'backups' / ('etapa6-' + stamp)
folder.mkdir(parents=True, mode=0o700)
for name in ('.env', '.release.env', 'docker-compose.oracle.yml', 'Caddyfile'):
    shutil.copy2(root / name, folder / name)
    (folder/name).chmod(0o600)
backup = folder / 'production.dump'
with backup.open('wb') as stream:
    run(compose + ['exec','-T','db','pg_dump','-U','fleet','-d','fleet','-Fc'], stdout=stream)
assert backup.stat().st_size > 0
with backup.open('rb') as stream:
    run(compose + ['exec','-T','db','pg_restore','--list'], stdin=stream, stdout=subprocess.DEVNULL)
with (folder/'previous-image.tar').open('wb') as stream:
    run(['sudo','docker','save',release],stdout=stream)
sql = "BEGIN READ ONLY; SET LOCAL statement_timeout = '5s'; SELECT version_num FROM alembic_version; COMMIT;"
migration = run(compose+['exec','-T','db','psql','-U','fleet','-d','fleet','-At','-c',sql],capture_output=True,text=True).stdout.strip().splitlines()
containers = json.loads(run(['sudo','docker','inspect','modial-frota-app-1','modial-frota-db-1','modial-frota-caddy-1'],capture_output=True,text=True).stdout)
summary = dict(backup_path=str(backup), backup_bytes=backup.stat().st_size,
    backup_sha256=hashlib.file_digest(backup.open('rb'),'sha256').hexdigest(),
    archive_list_verified=True, previous_image=release, previous_image_id=image['Id'],
    previous_image_archive=str(folder/'previous-image.tar'),
    previous_image_archive_bytes=(folder/'previous-image.tar').stat().st_size,
    configuration_preserved=True, configuration_path=str(folder),
    migration_output=migration,
    services=[dict(name=c['Name'],image=c['Config']['Image'],status=c['State']['Status'],health=c['State'].get('Health',{}).get('Status')) for c in containers])
(folder/'manifest.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary))
'''

if __name__ == '__main__':
    response = subprocess.run(['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
        '-o','ConnectTimeout=15','ubuntu@168.75.67.111','python3 -'],
        input=REMOTE, text=True, capture_output=True, timeout=240)
    if response.returncode:
        print(response.stderr)
        sys.exit(response.returncode)
    result = json.loads(response.stdout)
    (OUT/'backup-producao.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result,indent=2))
