"""Reuse the Stage 4 network guard with a small integration/units regression."""
from pathlib import Path
import sys

OUT = Path(__file__).resolve().parent
guard = (OUT.parent / 'evidencias-etapa-4' / 'regressao_offline.py').read_text(encoding='utf8')
# Execute only the network guard, not the full audit or its evidence writers.
exec(compile(guard.split('import pytest')[0], '<existing-offline-guard>', 'exec'))
import pytest
cases = [
    'tests/test_intelligent_planning.py::test_batch_lookup_units_unknowns_and_unavailable',
    'tests/test_intelligent_planning.py::test_over_capacity_unknown_fields_and_no_stop_removed',
    'tests/test_intelligent_planning.py::test_vehicle_edit_revalidates_confirmation_and_stale_revision',
    'tests/test_intelligent_planning.py::test_template_booking_revalidates_capacity',
    'tests/test_operations.py::test_operations_stale_gps_is_not_query_time',
    'tests/test_final_audit.py::test_compose_forwards_collector_and_optional_cargo_settings',
]
code = pytest.main(['-v', '--tb=short', '--junitxml=' + str(OUT / 'focado.xml'), *cases])
(OUT / 'rede-testes.json').write_text(json.dumps(dict(external_network='blocked',
    denied_attempts=len(denied), exit_code=code), indent=2)+'\n', encoding='utf8')
sys.exit(code)
