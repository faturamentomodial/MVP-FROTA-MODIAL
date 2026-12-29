"""Provider dispatch with Geoapify defaults and explicit legacy adapters."""
import json
import logging
import math
import re
from functools import lru_cache
from threading import Lock
from time import monotonic, sleep
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from fastapi import HTTPException
from app.core.config import settings
from app.services.routing_optimizer import optimal_order as optimal_order

_lock = Lock()
_last = {}
logger = logging.getLogger(__name__)


def request(base, path):
    if not base:
        raise HTTPException(503, "Provedor não configurado. Configure ROUTES_GEOCODER_URL e ROUTES_ROUTER_URL.")
    bucket = base + path.split('?')[0].split('/v1/')[0]
    with _lock:
        now = monotonic()
        interval = max(settings.routes_min_interval_seconds, 1 if 'nominatim.openstreetmap.org' in base else 0)
        if now - _last.get(bucket, -100) < interval:
            raise HTTPException(429, "Limite local do provedor. Aguarde e tente novamente.")
        _last[bucket] = now
    try:
        with urlopen(Request(base.rstrip('/') + path, headers={'User-Agent': 'Modial-RoutePlanning/1.0', 'Accept': 'application/json'}), timeout=settings.routes_timeout_seconds) as response:
            return json.loads(response.read(5_000_001))
    except HTTPError as exc:
        logger.warning('Route provider HTTP failure: base=%s status=%s', base, exc.code)
        detail = {
            403: 'Provedor de mapas recusou o acesso (HTTP 403). Verifique o bloqueio do IP do servidor e a configuração do provedor.',
            404: 'Endpoint do provedor não encontrado (HTTP 404). Confira ROUTES_GEOCODER_PROVIDER, ROUTES_GEOCODER_URL e ROUTES_ROUTER_URL.',
            429: 'Provedor excedeu o limite de uso. Aguarde e tente novamente.',
        }.get(exc.code, f'Provedor de mapas indisponível (HTTP {exc.code}). Tente novamente mais tarde.')
        raise HTTPException(429 if exc.code == 429 else 503, detail) from exc
    except (OSError, ValueError) as exc:
        logger.warning('Route provider connection or JSON failure: base=%s error=%s', base, type(exc).__name__)
        raise HTTPException(503, "Provedor indisponível ou resposta inválida; nenhum resultado estimado foi utilizado.") from exc


def geocode(address, fetch=None):
    variants = geocoding_address_variants(address)
    for index, query in enumerate(variants):
        if index:
            # Additional attempts share the same provider quota as the first one.
            sleep(max(settings.routes_min_interval_seconds, 1.1))
        result = (fetch or _geocode_exact)(query)
        if index:
            # A neighborhood or city centroid is not a street location.
            result = {**result, 'candidates': [p for p in result['candidates'] if p.get('street_found')]}
        if result['candidates']:
            return {**result, 'query_used': query, 'approximate': index > 0 or any(
                not p.get('house_number_found', False) for p in result['candidates'])}
    return result


def _geocode_exact(address):
    if settings.routes_geocoder_provider == 'geoapify':
        from app.services.geoapify import geocode
        return geocode(address)
    # A previous Photon configuration may remain when switching to Nominatim.
    host = urlsplit(settings.routes_geocoder_url).hostname or ''
    if ((settings.routes_geocoder_provider == 'nominatim' and host == 'photon.komoot.io')
            or (settings.routes_geocoder_provider == 'photon' and host == 'nominatim.openstreetmap.org')):
        raise HTTPException(503, 'Configuração de geocodificação incompatível. Ajuste ROUTES_GEOCODER_PROVIDER e ROUTES_GEOCODER_URL para o mesmo serviço e reinicie o backend.')
    if settings.routes_geocoder_provider == 'nominatim':
        return nominatim_geocode(address)
    try:
        rows = request(settings.routes_geocoder_url, '/api/?' + urlencode({'q': address, 'limit': 5}))['features']
        candidates = []
        for row in rows:
            lon, lat = row['geometry']['coordinates'][:2]
            props = row['properties']
            label = ', '.join(str(props[k]) for k in ('name', 'street', 'housenumber', 'postcode', 'city', 'state', 'country') if props.get(k))
            if math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180:
                candidates.append({'address': label or address, 'latitude': lat, 'longitude': lon,
                                   'street_found': bool(props.get('street') or props.get('osm_key') == 'highway'),
                                   'house_number_found': bool(props.get('housenumber'))})
        return {'candidates': candidates, 'selection_required': True, 'provider': 'photon'}
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(503, 'Resposta de geocodificação inválida.') from exc


def normalize_geocoding_address(address):
    address = ' '.join(address.split())
    # Expand common Brazilian abbreviations without dropping neighborhood/city.
    for abbreviation, expanded in (
        ('sra', 'Senhora'), ('sr', 'Senhor'), ('nsa', 'Nossa'),
        ('ns', 'Nossa Senhora'), ('jd', 'Jardim'), ('vl', 'Vila'),
        ('sta', 'Santa'), ('sto', 'Santo'), ('dr', 'Doutor'), ('dra', 'Doutora'),
        ('prof', 'Professor'), ('profa', 'Professora'), ('pres', 'Presidente'),
        ('eng', 'Engenheiro'), ('dep', 'Deputado'), ('ver', 'Vereador'),
        ('pca', 'Praca'), ('tv', 'Travessa'), ('trav', 'Travessa'),
        ('rod', 'Rodovia'), ('estr', 'Estrada'), ('pq', 'Parque'),
        ('res', 'Residencial'), ('cj', 'Conjunto'), ('av', 'Avenida'), ('r', 'Rua'),
    ):
        address = re.sub(r'(?<!\w)' + abbreviation + r'\.?(?!\w)', expanded, address, flags=re.IGNORECASE)
    address = re.sub(r'\s+[-\u2013\u2014]\s+', ', ', address)
    return address


def geocoding_address_variants(address):
    normalized = normalize_geocoding_address(address)
    # Remove delivery instructions and unit details, retaining geographic context.
    clean = re.sub(r'\([^)]*\)', '', normalized)
    clean = re.sub(
        r'(?<!\w)(?:apto?|apartamento|bloco|bl|sala|fundos|complemento|referencia|referência)\b\.?[^,]*',
        '', clean, flags=re.IGNORECASE,
    )
    clean = ', '.join(part.strip(' ,') for part in clean.split(',') if part.strip(' ,'))
    # Only strip numbers after a comma or at the end of the street component.
    # Street names such as "Rua 25 de Marco" must retain their numbers.
    street_only = re.sub(r',\s*(?:(?:n[º°o]?\.?|numero)\s*)?\d+[A-Za-z]?(?:-[A-Za-z])?(?=\s*(?:,|$))', '', clean, flags=re.IGNORECASE)
    street_only = re.sub(r'^((?:\S+\s+)+\S*[^\W\d_])\s+\d+[A-Za-z]?(?=,|$)', r'\1', street_only)
    without_type = re.sub(r'^(?:Rua|Avenida|Travessa|Praca|Praça|Estrada|Rodovia)\s+', '', street_only, flags=re.IGNORECASE)
    # A neighborhood or stale postcode can prevent a valid street from matching.
    # Keep the explicit municipality and state; never fall back to a city alone.
    locality = re.search(r',\s*([^,]+),\s*([A-Z]{2})(?:\s*,|\s*$)', clean)
    simplified = []
    if locality:
        street = clean.split(',')[0].strip()
        number = re.match(r'^\s*(\d+[A-Za-z]?)\b', clean.split(',')[1]) if ',' in clean else None
        city_state = f'{locality[1].strip()}, {locality[2]}'
        if number:
            simplified.append(f'{street}, {number[1]}, {city_state}')
        simplified.append(f'{street}, {city_state}')
    return list(dict.fromkeys(q for q in (normalized, clean, street_only, without_type, *simplified) if len(q) >= 5))


def nominatim_geocode(address):
    address = normalize_geocoding_address(address)
    if re.fullmatch(r'\d{5}-?\d{3}', address):
        digits = address.replace('-', '')
        address = digits[:5] + '-' + digits[5:]
    return _nominatim_geocode(address, settings.routes_geocoder_url, int(monotonic() // 86400))


@lru_cache(maxsize=256)
def _nominatim_geocode(address, base, cache_period):
    data = request(base, '/search?' + urlencode({
        ('postalcode' if re.fullmatch(r'\d{5}-\d{3}', address) else 'q'): address,
        'format': 'jsonv2', 'addressdetails': 1, 'countrycodes': 'br',
        'accept-language': 'pt-BR', 'limit': 5, 'dedupe': 1,
    }))
    try:
        if not isinstance(data, list):
            raise ValueError()
        candidates = []
        for row in data[:5]:
            lat, lon = float(row['lat']), float(row['lon'])
            if not math.isfinite(lat) or not math.isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
                raise ValueError()
            details = row.get('address', {})
            candidates.append({'address': row['display_name'], 'latitude': lat, 'longitude': lon,
                               'components': {'street': details.get('road', ''),
                                              'city': details.get('city') or details.get('town') or details.get('municipality', ''),
                                              'number': details.get('house_number', ''),
                                              'neighborhood': details.get('suburb') or details.get('neighbourhood', ''),
                                              'country_code': details.get('country_code', '')},
                               'result_type': row.get('addresstype', row.get('type', '')),
                               'house_number_found': bool(details.get('house_number')),
                               'street_found': bool(details.get('road') or row.get('class') == 'highway' or row.get('category') == 'highway')})
        return {'candidates': candidates, 'selection_required': True, 'provider': 'nominatim',
                'attribution': 'OpenStreetMap contributors'}
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise HTTPException(503, 'Resposta de geocodifica\u00e7\u00e3o Nominatim inv\u00e1lida.') from exc


def coordinates(points):
    return ';'.join(f"{p['longitude']},{p['latitude']}" for p in points)


def matrix(points):
    if settings.routes_router_provider == 'geoapify':
        from app.services.geoapify import matrix
        return matrix(points)
    data = request(settings.routes_router_url, '/table/v1/driving/' + coordinates(points) + '?annotations=duration,distance')
    try:
        if data['code'] != 'Ok':
            raise ValueError()
        for key in ('durations', 'distances'):
            rows = data[key]
            if len(rows) != len(points) or any(len(r) != len(points) for r in rows):
                raise ValueError()
            if any(v is None or not math.isfinite(v) or v < 0 for r in rows for v in r):
                raise ValueError()
        return data
    except (KeyError, TypeError, ValueError):
        raise HTTPException(422, 'Matriz viária incompleta ou destino inacessível. Revise os endereços.')


def geometry(points):
    if settings.routes_router_provider == 'geoapify':
        from app.services.geoapify import geometry
        return geometry(points)
    data = request(settings.routes_router_url, '/route/v1/driving/' + coordinates(points) + '?overview=full&geometries=geojson&steps=false')
    try:
        route = data['routes'][0]
        if data['code'] != 'Ok' or route['geometry']['type'] != 'LineString' or len(route['geometry']['coordinates']) < 2:
            raise ValueError()
        for lon, lat in route['geometry']['coordinates']:
            if not math.isfinite(lat) or not math.isfinite(lon) or not -90 <= lat <= 90 or not -180 <= lon <= 180:
                raise ValueError()
        return {'geometry': route['geometry'], 'distance': route['distance'], 'duration': route['duration']}
    except (KeyError, IndexError, TypeError, ValueError):
        raise HTTPException(422, 'Percurso viário indisponível para os destinos.')


def planning_stops(data, *, merge=True):
    from app.services.route_stops import invoice_key, invoice_label
    if data.get('addresses'):
        return [{**p, 'invoices': [], 'invoice_keys': [], 'cargo': []} for p in data['addresses']]
    stops, groups = [], {}
    for note in data.get('invoices', []):
        point = note['destination']
        # Preserve independent visits with different appointment windows.
        key = (point['latitude'], point['longitude'], note.get('window_start'), note.get('window_end'))
        if merge:
            index = groups.get(key)
        else:
            index = len(stops)-1 if stops and key == stops[-1].get('_group') else None
        if index is None:
            index = len(stops)
            groups[key] = index
            stops.append({**point, 'invoices': [], 'invoice_keys': [], 'cargo': [], '_group': key})
        stop = stops[index]
        stop['invoices'].append(invoice_label(data, note))
        stop['invoice_keys'].append(invoice_key(note))
        stop['cargo'].append({k:v for k,v in note.items() if k != 'destination'})
    return stops


def vehicle_planning_data(vehicle):
    return {k:getattr(vehicle, k) for k in ('id', 'tipo', 'max_weight_kg', 'max_volume_m3', 'average_km_l', 'operational_restrictions')} if vehicle else {}


def calculate_planning(data, *, optimize=True, vehicle=None, require_matrix=True):
    """One provider orchestration and one persisted planning result."""
    from app.services.routing_optimizer import plan_order
    from app.services.route_stops import invoice_key
    stops = planning_stops(data, merge=optimize)
    if not data.get('origin') or not stops:
        raise HTTPException(422, 'Informe origem e ao menos uma parada')
    origin, end = data['origin'], data.get('return_point') or data['origin']
    points = [origin, *stops, end]
    # Legacy address-only manual templates never requested a matrix. Preserve
    # that contract; unknown forecasts remain explicit until a timed execution.
    use_matrix = require_matrix or optimize or bool(data.get('departure_at')) or bool(data.get('invoices'))
    route_matrix = matrix(points) if use_matrix else None
    if route_matrix:
        order, planning = plan_order(stops, route_matrix, optimize=optimize,
            objective=data.get('objective', 'duration'), departure_at=data.get('departure_at'), vehicle=vehicle)
    else:
        order = list(range(1,len(stops)+1))
        planning = dict(algorithm='manual', feasible=True, optimality_proven=False,
            violations=[], warnings=['Horários e capacidade não verificados neste template sem dados operacionais.'], timeline=[], return_at=None)
    result = geometry([origin, *[points[i] for i in order], end])
    if not all(isinstance(result[k], (float,int)) and math.isfinite(result[k]) and result[k] >= 0 for k in ('distance', 'duration')):
        raise HTTPException(422, 'Estimativa inválida do provedor')
    data['stops'] = [{k:v for k,v in stops[i-1].items() if k not in ('_group','cargo')} for i in order]
    if data.get('addresses'):
        data['addresses'] = [{k:v for k,v in s.items() if k not in ('cargo','invoices','invoice_keys','_group')} for s in data['stops']]
    else:
        notes = {invoice_key(n): n for n in data['invoices']}
        data['invoices'] = [notes[key] for s in data['stops'] for key in s['invoice_keys']]
    data['result'] = {**result, 'planning': planning, 'provider': settings.routes_router_provider,
        'truck_restrictions_supported': False, 'warning': 'O perfil de direção não considera restrições legais de caminhões. Revisão humana obrigatória.' if data.get('profile') == 'truck' else None,
        'algorithm': planning['algorithm'], 'objective': data.get('objective', 'duration'),
        'return_to_origin': (origin['latitude'], origin['longitude']) == (end['latitude'], end['longitude'])}
    if route_matrix:
        data['result'].update(matrix={k:route_matrix[k] for k in ('durations','distances')}, matrix_points=[{k:p[k] for k in ('address','latitude','longitude','invoice_keys') if k in p} for p in points])
    return data


def refresh_planning(data, vehicle, departure_at=None):
    """Validate a selected vehicle/date against the saved road matrix, no HTTP."""
    from app.services.routing_optimizer import plan_order
    result = data.get('result') or {}
    if not result.get('matrix') or not result.get('matrix_points'):
        return
    previous = result['matrix_points']
    from app.services.route_stops import invoice_key
    notes = {invoice_key(n):n for n in data.get('invoices', [])}
    stops = [{**s,'cargo':[notes[key] for key in s.get('invoice_keys', []) if key in notes]} for s in data['stops']]
    if len(previous) != len(stops)+2:
        result['planning'] = dict(feasible=True, warnings=['Matriz legada: recalcule para verificar carga e horários.'],
            violations=[], timeline=[], return_at=None, algorithm=result.get('algorithm', 'manual'), optimality_proven=False)
        return
    remaining = list(range(1,len(previous)-1))
    nodes = [0]
    for stop in stops:
        match = next((i for i in remaining if
            (previous[i]['latitude'], previous[i]['longitude']) == (stop['latitude'], stop['longitude'])
            and previous[i].get('invoice_keys', []) == stop.get('invoice_keys', [])), None)
        if match is None:
            raise HTTPException(422, 'Percurso alterado: recalcule a matriz antes de confirmar')
        nodes.append(match);remaining.remove(match)
    nodes.append(len(previous)-1)
    route_matrix = {k:[[result['matrix'][k][i][j] for j in nodes] for i in nodes] for k in ('durations','distances')}
    _, planning = plan_order(stops, route_matrix, optimize=False,
        departure_at=departure_at or data.get('departure_at'), vehicle=vehicle_planning_data(vehicle))
    old = result.get('planning') or {}
    planning.update(algorithm=old.get('algorithm', 'manual'), optimality_proven=False)
    result['planning'] = planning
    if not planning['feasible']:
        raise HTTPException(422, 'Planejamento inviável para veículo e horário: ' + '; '.join(planning['violations']))
