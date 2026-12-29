"""Local-only source and version-control inventory; never reads .env secrets."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
ORIGINAL = ROOT.with_name('MVP FROTA')


def git(*args, cwd=ROOT):
    return subprocess.check_output(['git', *args], cwd=cwd, stderr=subprocess.DEVNULL)


syntax = []
duplicates = []
for path in (ROOT / 'backend').rglob('*.py'):
    if any(part.startswith(('.', '__pycache__')) for part in path.relative_to(ROOT / 'backend').parts):
        continue
    tree = ast.parse(path.read_text(encoding='utf-8-sig'))
    syntax.append(str(path.relative_to(ROOT)))
    names = [node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    duplicates.extend(str(path.relative_to(ROOT)) + ':' + name for name in set(names) if names.count(name) > 1)
assert not duplicates, duplicates
patch = git('diff', '--binary', '--', 'backend/app/services/tracking.py', 'backend/tests/test_tracking.py', 'docs/rastreamento.md', cwd=ORIGINAL)
digest = hashlib.sha256(patch).hexdigest()
expected = '76f2eb4ff6d12be7c3d09f42ef23bc04f88d664606a05457067d8ddb2a5d4547'
assert digest == expected
assert git('branch', '--show-current').decode().strip() == 'feature/central-logistica-v2'
result = dict(
    syntax_files=len(syntax), duplicate_top_level_definitions=duplicates,
    original_branch=git('branch', '--show-current', cwd=ORIGINAL).decode().strip(),
    original_tracking_patch_sha256=digest, original_patch_preserved=True,
    feature_head=git('rev-parse', 'HEAD').decode().strip(),
    main_head=git('rev-parse', 'main').decode().strip(),
    commits_ahead_behind=git('rev-list', '--left-right', '--count', 'main...HEAD').decode().strip(),
    tracked_env_files=git('ls-files', '--', '.env', 'backend/.env', 'frontend/.env').decode().splitlines(),
    dependencies_changed=git('diff', '--name-only', 'main', '--', 'backend/requirements.txt', 'backend/requirements-dev.txt', 'frontend/package.json', 'frontend/package-lock.json').decode().splitlines(),
    intentional_reexports=['app.models.__init__', 'route_planning.optimal_order'],
    unused_imports_removed=['api.trips.Checklist', 'services.trips.status', 'api.route_templates.datetime/time/timedelta'],
    note='AST is syntax/inventory evidence, not a whole-program reachability or vulnerability proof.',
)
assert not result['tracked_env_files'] and not result['dependencies_changed']
(OUT / 'integridade.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
(OUT / 'comparativo-main.txt').write_bytes(git('diff', '--stat', 'main'))
(OUT / 'commits.txt').write_bytes(git('log', 'main..HEAD', '--format=%H %s'))
print(json.dumps(result, ensure_ascii=False, indent=2))
