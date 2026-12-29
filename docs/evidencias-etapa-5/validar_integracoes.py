"""Controlled one-shot checks. Never starts the app, worker or production writes.

Run from backend. Raw provider/ERP data stays in memory; output is aggregated.
The SSH target is an operator argument, never included in evidence.
"""
import argparse
from datetime import UTC, datetime, timedelta
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))
os.environ['DATABASE_URL'] = 'sqlite+pysqlite:///:memory:'
os.environ['TRACKING_SYNC_ENABLED'] = 'false'
os.environ['ENVIRONMENT'] = 'development'

from app.core.config import settings
from app.core.database import Base, SessionLocal, engine
import app.models
from app.models import Vehicle
from app.models.entities import VehicleTracking
from app.services import tracking, sankhya, operations

REMOTE = r'''
import json
from sqlalchemy import text
from app.core.database import engine
with engine.connect() as c:
    c.execute(text('SET TRANSACTION READ ONLY'))
    c.execute(text("SET LOCAL statement_timeout = '5000ms'"))
    vehicles = [dict(r) for r in c.execute(text("SELECT v.placa, t.tracker_id, t.active FROM vehicles v LEFT JOIN vehicle_tracking t ON t.vehicle_id=v.id WHERE v.ativo=true ORDER BY v.id LIMIT 20")).mappings()]
    row = c.execute(text("SELECT data->'invoices'->0 AS invoice FROM route_plans WHERE data->'invoices'->0->>'external_id' IS NOT NULL ORDER BY id DESC LIMIT 1")).mappings().first()
    invoice = row['invoice'] if row else None
    if invoice:
        invoice = {k: invoice.get(k) for k in ('number','external_id','company','series','partner','volumes','destination')}
    print(json.dumps({'vehicles':vehicles,'invoice':invoice}))
    c.rollback()
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--ssh-target', required=True)
    args = parser.parse_args()
    result = dict(started_at=datetime.now(UTC).isoformat(), collector_enabled=False,
                  production_writes=False, raw_payloads_saved=False, calls=[])
    output = Path(__file__).with_name('integracoes-reais.json')
    try:
        remote = subprocess.run(['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
            '-o', 'ConnectTimeout=15', args.ssh_target,
            'sudo docker exec -i $(sudo docker ps --filter label=com.docker.compose.service=app --format "{{.ID}}") python -'],
            input=REMOTE, text=True, capture_output=True, timeout=35)
        if remote.returncode:
            raise RuntimeError('Operational reference unavailable; no provider calls attempted')
        reference = json.loads(remote.stdout)
        result['operational_reference'] = dict(read_only=True, vehicle_rows=len(reference['vehicles']),
                                                invoice_found=bool(reference['invoice']))
        Base.metadata.create_all(engine)
        original_urlopen = tracking.urlopen
        counts = {'positron': 0, 'sankhya': 0}

        def bounded_open(provider, original, limit):
            def send(request, **kwargs):
                if counts[provider] >= limit:
                    raise RuntimeError('HTTP budget exhausted')
                counts[provider] += 1
                event = dict(provider=provider, sequence=counts[provider],
                             purpose=('authentication' if counts[provider] == 1 else 'read'),
                             at=datetime.now(UTC).isoformat())
                result['calls'].append(event)
                try:
                    response = original(request, **kwargs)
                    event['http_status'] = response.status
                    return response
                except Exception as exc:
                    event['http_status'] = getattr(exc, 'code', None)
                    event['error_type'] = type(exc).__name__
                    # Stop immediately: do not allow the client's 401 retry.
                    raise RuntimeError('Stopped external window after HTTP failure') from None
            return send

        tracking.urlopen = bounded_open('positron', original_urlopen, 3)
        provider = tracking.PositronTrackingProvider()
        vehicles = provider.vehicles()
        positions = provider.positions()
        by_id = {str(v['id']): v for v in vehicles}
        plate = lambda value: ''.join(c for c in value.upper() if c.isalnum())
        matched = mismatched = unmatched = 0
        with SessionLocal() as db:
            for row in reference['vehicles']:
                if not row['active'] or not row['tracker_id']:
                    unmatched += 1
                    continue
                rv = by_id.get(str(row['tracker_id']))
                if not rv or plate(rv['licensePlate']) != plate(row['placa']):
                    mismatched += 1
                    continue
                matched += 1
                v = Vehicle(placa=row['placa'], marca='Homologacao', modelo='Referencia', tipo='Bau', km_atual=0)
                db.add(v)
                db.flush()
                db.add(VehicleTracking(vehicle_id=v.id, provider='POSITRON', tracker_id=str(row['tracker_id']), active=True))
            db.commit()
            from sqlalchemy import select
            links = {v.tracker_id: v for v in db.scalars(select(VehicleTracking))}
            stored = tracking.persist_positions(db, positions, links)
            now = datetime.now(UTC)
            view = operations.snapshot(db, now-timedelta(days=1), now+timedelta(days=1), now=now)
            projected = [v['position'] for v in view['vehicles'] if v['position']]
            source = {(p.latitude, p.longitude, p.recorded_at, p.speed) for p in positions}
            compatible = all((p['latitude'],p['longitude'],p['recorded_at'],p['speed']) in source for p in projected)
            result['positron'] = dict(authentication='passed', authorized_vehicles=len(vehicles),
                matched_active_links=matched, mismatched_active_links=mismatched,
                vehicles_without_active_link=unmatched, valid_positions=len(positions),
                positions_with_speed=sum(p.speed is not None for p in positions),
                timestamps_have_timezone=all(p.recorded_at.utcoffset() is not None for p in positions),
                earliest_gps_at=min((p.recorded_at for p in positions), default=None),
                latest_gps_at=max((p.recorded_at for p in positions), default=None),
                stale_positions=sum((now-p.recorded_at).total_seconds()>settings.tracking_stale_seconds for p in positions),
                future_positions=sum(p.recorded_at>now+timedelta(minutes=5) for p in positions),
                positions_stored_in_memory=stored, central_projected_positions=len(projected),
                central_preserves_coordinates_time_speed=compatible,
                speed_unit='not contractually confirmed', timezone_without_offset='existing UTC interpretation; vendor confirmation pending',
                contractual_limits='not found', continuous_interval='blocked pending contract')

        sample = reference['invoice']
        if sample and str(sample.get('number','')).isdigit():
            sankhya.urlopen = bounded_open('sankhya', sankhya.urlopen, 2)
            original_query = sankhya.query
            raw_rows = []
            def capture_query(sql):
                if not sql.lstrip().upper().startswith('SELECT'):
                    raise RuntimeError('Read-only SQL required')
                rows = original_query(sql)
                raw_rows.extend(rows)
                return rows
            sankhya.query = capture_query
            invoices = sankhya.lookup_invoice(str(sample['number']))
            selected = [i for i in invoices if i['external_id'] == str(sample['external_id'])]
            item = selected[0] if len(selected)==1 else None
            compared = {}
            if item:
                for key in ('number','external_id','company','series','partner','volumes'):
                    if sample.get(key) is not None:
                        compared[key] = str(item[key]) == str(sample[key])
                destination = sample.get('destination')
                if isinstance(destination, dict) and destination.get('address'):
                    compared['address_text'] = item['address'] == destination['address']
            result['sankhya'] = dict(authentication='passed', sample_size=1, returned_invoices=len(invoices),
                exact_nunota_match=len(selected)==1, comparison_with_operational_record=compared,
                returned_fields_present={k:bool(item and item.get(k) is not None and str(item[k]).strip()) for k in
                    ('external_id','number','company','series','partner','address','volumes')},
                raw_erp_identity_matches_normalization=bool(item and any(str(r['NUNOTA'])==item['external_id'] and str(r['NUMNOTA'])==item['number'] and str(r['CODEMP'])==item['company'] for r in raw_rows)),
                weight_mapping_configured=bool(settings.sankhya_weight_field and settings.sankhya_weight_unit),
                volume_mapping_configured=bool(settings.sankhya_volume_field and settings.sankhya_volume_unit),
                cargo_unknown=bool(item and item['weight_kg'] is None and item['volume_m3'] is None),
                tenant_units='pending administrative evidence', independent_erp_screen_or_document='not available')
        else:
            result['sankhya'] = dict(status='blocked', reason='No numeric existing ERP sample in bounded reference query; previous evidence reused')
        result['status'] = 'window_completed_with_pending_contract_and_units'
    except Exception as exc:
        result['status'] = 'window_stopped'
        result['error_type'] = type(exc).__name__
        # Exception messages/bodies can contain private provider material.
    finally:
        result['ended_at'] = datetime.now(UTC).isoformat()
        output.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str)+'\n', encoding='utf8')
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))


if __name__ == '__main__':
    main()
