"""Summarize completed gates; fail if a gate or baseline preservation is missing."""
import json
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

OUT = Path(__file__).resolve().parent


def junit(path):
    root = ET.parse(path).getroot()
    suites = list(root.iter('testsuite'))
    return dict(tests=sum(int(s.get('tests', 0)) for s in suites),
                failures=sum(int(s.get('failures', 0)) for s in suites),
                errors=sum(int(s.get('errors', 0)) for s in suites),
                skipped=sum(int(s.get('skipped', 0)) for s in suites),
                seconds=sum(float(s.get('time', 0)) for s in suites)), Counter(
                    (case.get('classname'), stable_name(case.get('name'))) for case in root.iter('testcase'))


def stable_name(name):
    # This existing parametrization embeds freshly issued/expired test tokens.
    # Normalize its dynamic suffix but retain multiplicity with Counter.
    if name.startswith('test_invalid_missing_user_and_expired_token_rejected['):
        return name.split('[', 1)[0]
    return name


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


backend, cases = junit(OUT / 'backend-completo.xml')
baseline, old_cases = junit(OUT.parent / 'evidencias-etapa-3/backend-completo.xml')
focused, _ = junit(OUT / 'focado.xml')
extra, _ = junit(OUT / 'focado-adicional.xml')
assert backend['tests'] == 322 and not any(backend[k] for k in ('failures', 'errors', 'skipped'))
assert baseline['tests'] == 308 and not old_cases - cases
assert sum((cases - old_cases).values()) == 14
network = read(OUT / 'rede.json')
assert network['exit_code'] == 0
pg = read(OUT / 'postgresql.json')
assert pg['completed'] and pg['cluster_stopped']
ui = {name: read(OUT / folder / 'interface.json') for name, folder in (
    ('roteirizador', 'ui-roteirizador'), ('custos', 'ui-custos-final'))}
assert all(row['completed'] and not row['javascript_errors'] for row in ui.values())
assert read(OUT / 'frontend-exit.json') == dict(tests=0, build=0, unused=0)
assert read(OUT / 'interface-exit.json') == dict(roteirizador=0, custos=0)
result = dict(backend=backend, baseline=baseline, baseline_cases_removed=[], new_backend_cases=14,
              focused=focused, additional=extra, frontend_tests=19, frontend_build_exit=0,
              browser_checks=sum(len(row['checks']) for row in ui.values()),
              postgres_checks=pg['checks'], postgres_cluster_stopped=pg['cluster_stopped'],
              network=network, commit_push_merge_deploy_performed=False,
              production_accessed=False, approval='pending',
              real_integrations='pending explicit authorization and contractual/unit validation')
(OUT / 'resumo-validacao.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf8')
# Normalize PowerShell UTF-16 logs for text review, only after their writers exit.
for path in OUT.rglob('*.log'):
    raw = path.read_bytes()
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        path.write_text(raw.decode('utf16'), encoding='utf8')
print(json.dumps(result, ensure_ascii=False, indent=2))
