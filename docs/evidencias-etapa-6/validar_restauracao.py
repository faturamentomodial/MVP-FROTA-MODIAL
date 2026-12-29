"""Restore real backup locally, migrate the copy, prove application rollback reads.

Never starts the application or calls providers. Raw data stays in ignored storage.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
PG = Path(tempfile.gettempdir())/'modial-central-v2-baseline/pgsql/bin'
PRIVATE = ROOT/'storage/backups/etapa6'
PRIVATE.mkdir(parents=True, exist_ok=True)
DATA = PRIVATE/'pgdata'
PORT = 55446
flags = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}
result = {'checks': {}, 'port': PORT, 'raw_data_versioned': False}
started = False
env = os.environ.copy()
env.update(DATABASE_URL=f'postgresql+psycopg://etapa6@127.0.0.1:{PORT}/restore6',
    ENVIRONMENT='test',TRACKING_SYNC_ENABLED='false',POSITRON_LOGIN='',POSITRON_PASSWORD='',
    SANKHYA_CLIENT_ID='',SANKHYA_CLIENT_SECRET='',SANKHYA_TOKEN='',GEOAPIFY_API_KEY='')

def run(args, **kwargs):
    with (PRIVATE/'restore.log').open('ab') as log:
        response = subprocess.run(args, stdout=log, stderr=log, env=env,
            timeout=150, **flags, **kwargs)
    if response.returncode:
        raise RuntimeError('Restore validation command failed; inspect private restore.log')

try:
    manifest = json.loads((OUT/'backup-producao.json').read_text())
    backup = PRIVATE/'production.dump'
    if not backup.exists():
        run(['scp','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
            'ubuntu@168.75.67.111:'+manifest['backup_path'],str(backup)])
    with backup.open('rb') as stream:
        assert hashlib.file_digest(stream,'sha256').hexdigest() == manifest['backup_sha256']
    result['checks']['download_sha256'] = 'passed'
    fresh = not DATA.exists()
    if fresh:
        run([str(PG/'initdb.exe'),'-D',str(DATA),'-U','etapa6','-A','trust','--encoding=UTF8','--locale=C'])
    run([str(PG/'pg_ctl.exe'),'-D',str(DATA),'-l',str(PRIVATE/'server.log'),'-o',f'-p {PORT} -h 127.0.0.1','-w','start'])
    started = True
    if fresh:
        run([str(PG/'createdb.exe'),'-h','127.0.0.1','-p',str(PORT),'-U','etapa6','restore6'])
        run([str(PG/'pg_restore.exe'),'-h','127.0.0.1','-p',str(PORT),'-U','etapa6','-d','restore6',
            '--exit-on-error','--no-owner','--no-acl',str(backup)])
    result['checks']['actual_production_backup_restore'] = 'passed'
    import psycopg
    from psycopg import sql
    with psycopg.connect(f'host=127.0.0.1 port={PORT} user=etapa6 dbname=restore6', autocommit=True) as connection:
        def counts():
            tables = connection.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename <> 'alembic_version' ORDER BY tablename").fetchall()
            return {table: connection.execute(sql.SQL('SELECT count(*) FROM {}').format(sql.Identifier(table))).fetchone()[0] for (table,) in tables}
        before = counts()
        result['migration_before'] = connection.execute('SELECT version_num FROM alembic_version').fetchone()[0]
        run([sys.executable,'-m','alembic','upgrade','head'],cwd=ROOT/'backend')
        after = counts()
        assert all(after[table] == count for table,count in before.items())
        result['checks']['all_existing_table_row_counts_preserved'] = 'passed'
        result['existing_table_count'] = len(before)
        result['new_tables'] = sorted(after.keys()-before.keys())
        result['migration_after'] = connection.execute('SELECT version_num FROM alembic_version').fetchone()[0]
    legacy = PRIVATE/'previous-source'
    legacy.mkdir()
    archive = subprocess.run(['git','archive',manifest['previous_image'].split(':')[1],'backend'],cwd=ROOT,capture_output=True,check=True,**flags)
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as bundle:
        bundle.extractall(legacy,filter='data')
    run([sys.executable,'-c',
        'from sqlalchemy import select; from app.core.database import SessionLocal; from app.models import Vehicle, Trip; '
        'db=SessionLocal(); list(db.scalars(select(Vehicle).limit(1))); list(db.scalars(select(Trip).limit(1))); db.close()'],
        cwd=legacy/'backend')
    result['checks']['previous_application_reads_migrated_backup'] = 'passed'
    result['completed'] = True
finally:
    if started:
        run([str(PG/'pg_ctl.exe'),'-D',str(DATA),'-m','fast','-w','stop'])
        result['cluster_stopped'] = True
    (OUT/'restauracao.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result,indent=2))
