"""Single route sequencing implementation for plans, templates and tasks."""

from functools import lru_cache
from math import isfinite
from collections.abc import Sequence


def optimal_order(
    cost: Sequence[Sequence[float]], *, separate_return: bool = False
) -> list[int]:
    """Order intermediate stops, starting at index 0.

    By default the route returns to index 0. With separate_return=True the
    last matrix node is the fixed return destination, never a visit.
    The caller's matrix is not modified.
    """
    size = len(cost)
    if size < (2 if separate_return else 1) or any(len(row) != size for row in cost):
        raise ValueError("Invalid route cost matrix dimensions")
    if any(not isfinite(value) or value < 0 for row in cost for value in row):
        raise ValueError("Route costs must be finite and non-negative")

    n = size - (2 if separate_return else 1)
    end = size - 1 if separate_return else 0

    if n > 10:
        order, remaining, current = [], set(range(1, n + 1)), 0
        while remaining:
            current = min(remaining, key=lambda j: (cost[current][j], j))
            order.append(current)
            remaining.remove(current)
        return order

    @lru_cache(None)
    def solve(current: int, remaining: int) -> tuple[float, tuple[int, ...]]:
        if not remaining:
            return cost[current][end], ()
        candidates = []
        for j in range(1, n + 1):
            bit = 1 << (j - 1)
            if remaining & bit:
                tail_cost, tail = solve(j, remaining ^ bit)
                candidates.append((cost[current][j] + tail_cost, (j,) + tail))
        return min(candidates)

    return list(solve(0, (1 << n) - 1)[1])


def evaluate_route(order, stops, durations, distances, *, departure_at=None, vehicle=None):
    """Meters/seconds/kg/m³. Unknown values retain a conservative lower bound.

    Deliveries leave the depot loaded; at each stop unload before collecting.
    Windows bound the start of service. No stop is removed on infeasibility.
    """
    from datetime import datetime, timedelta
    vehicle = vehicle or {}
    start = datetime.fromisoformat(departure_at) if departure_at else None
    warnings, errors, timeline = set(), [], []
    all_notes = [n for stop in stops for n in stop.get('cargo', [])]
    loads, unknown, peaks = {}, {}, {}
    for field, cap in (('weight_kg', 'max_weight_kg'), ('volume_m3', 'max_volume_m3')):
        unknown[field] = any(n.get(field) is None for n in all_notes) or any(not s.get('cargo') for s in stops) or vehicle.get('carried_unknown_'+field, False)
        loads[field] = sum(n.get(field) or 0 for n in all_notes if n.get('operation', 'DELIVERY') == 'DELIVERY') + vehicle.get('carried_'+field, 0)
        peaks[field] = loads[field]
        if unknown[field]:
            warnings.add(f'{field}: carga desconhecida; ocupação não verificada integralmente.')
        if vehicle.get(cap) is None:
            warnings.add(f'{cap}: capacidade do veículo não configurada.')
    if vehicle.get('operational_restrictions'):
        warnings.add('Restrições textuais do veículo exigem conferência: ' + vehicle['operational_restrictions'])
    warnings.add('Restrições viárias de caminhões e rodízio não verificados pelo provedor.')
    if not start:
        warnings.add('Saída não informada: horários previstos indisponíveis.')
    def capacity(label):
        for field, cap in (('weight_kg', 'max_weight_kg'), ('volume_m3', 'max_volume_m3')):
            if vehicle.get(cap) is not None and loads[field] > vehicle[cap] + 1e-9:
                errors.append(f'{label}: {field} excede {cap} ({loads[field]:.3f} > {vehicle[cap]:.3f}).')
    capacity('Origem')
    elapsed, distance, driving, current = 0., 0., 0., 0
    exact_time = start is not None
    for node in order:
        stop = stops[node-1]
        elapsed += durations[current][node]
        driving += durations[current][node]
        distance += distances[current][node]
        lower_arrival = start + timedelta(seconds=elapsed) if start else None
        window_start = max((datetime.fromisoformat(n['window_start']) for n in stop.get('cargo', []) if n.get('window_start')), default=None)
        window_end = min((datetime.fromisoformat(n['window_end']) for n in stop.get('cargo', []) if n.get('window_end')), default=None)
        if window_start and window_end and window_start > window_end:
            errors.append(f'Parada {node}: janelas de atendimento incompatíveis.')
        if (window_start or window_end) and not start:
            warnings.add('Janelas de atendimento não verificadas sem horário de saída.')
        if lower_arrival and window_start and lower_arrival < window_start:
            elapsed += (window_start-lower_arrival).total_seconds()
            lower_arrival = window_start
        if lower_arrival and window_end and lower_arrival > window_end:
            errors.append(f'Parada {node}: chegada após janela de atendimento.')
        if (window_start or window_end) and not exact_time:
            warnings.add('Janelas parcialmente verificadas: há tempos de atendimento desconhecidos.')
        for note in stop.get('cargo', []):
            if vehicle.get('tipo', '').casefold() in [t.casefold() for t in note.get('forbidden_vehicle_types', [])]:
                errors.append(f'Parada {node}: tipo de veículo proibido pelo cliente.')
        for field in loads:
            loads[field] -= sum(n.get(field) or 0 for n in stop.get('cargo', []) if n.get('operation', 'DELIVERY') == 'DELIVERY')
            loads[field] += sum(n.get(field) or 0 for n in stop.get('cargo', []) if n.get('operation') == 'PICKUP')
            peaks[field] = max(peaks[field], loads[field])
        capacity(f'Parada {node}')
        service = [n.get('service_minutes') for n in stop.get('cargo', [])]
        service_known = bool(service) and all(v is not None for v in service)
        arrival = lower_arrival.isoformat() if lower_arrival and exact_time else None
        elapsed += sum(v or 0 for v in service) * 60
        exact_time = exact_time and service_known
        if not service_known:
            warnings.add('Tempo de atendimento desconhecido: duração total e retorno indisponíveis.')
        timeline.append(dict(node=node, address=stop['address'], invoices=stop.get('invoices', []),
            invoice_keys=stop.get('invoice_keys', []), arrival_at=arrival,
            departure_at=(start+timedelta(seconds=elapsed)).isoformat() if exact_time else None,
            weight_kg=None if unknown['weight_kg'] else loads['weight_kg'],
            volume_m3=None if unknown['volume_m3'] else loads['volume_m3']))
        current = node
    end = len(durations)-1
    elapsed += durations[current][end]
    driving += durations[current][end]
    distance += distances[current][end]
    total_weight = sum(n.get('weight_kg') or 0 for n in all_notes)
    total_volume = sum(n.get('volume_m3') or 0 for n in all_notes)
    return dict(feasible=not errors, violations=list(dict.fromkeys(errors)), warnings=sorted(warnings),
        timeline=timeline, distance_m=distance, driving_seconds=driving,
        total_seconds=elapsed if exact_time else None,
        return_at=(start+timedelta(seconds=elapsed)).isoformat() if exact_time else None,
        total_weight_kg=None if unknown['weight_kg'] else total_weight,
        total_volume_m3=None if unknown['volume_m3'] else total_volume,
        total_volumes=sum(n['volumes'] for n in all_notes) if all_notes and all(n.get('volumes') is not None for n in all_notes) else None,
        peak_weight_kg=None if unknown['weight_kg'] else peaks['weight_kg'],
        peak_volume_m3=None if unknown['volume_m3'] else peaks['volume_m3'],
        weight_occupancy_percent=round(peaks['weight_kg']/vehicle['max_weight_kg']*100, 1) if not unknown['weight_kg'] and vehicle.get('max_weight_kg') else None,
        volume_occupancy_percent=round(peaks['volume_m3']/vehicle['max_volume_m3']*100, 1) if not unknown['volume_m3'] and vehicle.get('max_volume_m3') else None,
        vehicle_snapshot=vehicle)


def plan_order(stops, matrix, *, optimize=True, objective='duration', departure_at=None, vehicle=None):
    """Use the shared exact sequencer, then bounded constrained search as needed."""
    from itertools import permutations
    count = len(stops)
    costs = matrix['distances' if objective == 'distance' else 'durations']
    seed = optimal_order(costs, separate_return=True) if optimize else list(range(1, count+1))
    def evaluate(order):
        return evaluate_route(order, stops, matrix['durations'], matrix['distances'],
                              departure_at=departure_at, vehicle=vehicle)
    def score(order):
        path = [0, *order, count+1]
        return sum(costs[a][b] for a,b in zip(path,path[1:]))
    report = evaluate(seed)
    algorithm = 'manual' if not optimize else 'held-karp' if count <= 10 else 'nearest-neighbour'
    proven = optimize and count <= 10
    # If the unconstrained optimum is feasible it is also optimal for the known
    # restrictions. Otherwise search exactly only in a small bounded domain.
    if optimize and not report['feasible']:
        if count <= 8:
            best = None
            for candidate in permutations(range(1,count+1)):
                value = score(candidate)
                if best is not None and value >= best[0]:
                    continue
                candidate_report = evaluate(candidate)
                if candidate_report['feasible']:
                    best = (value, list(candidate), candidate_report)
            if best:
                _, seed, report = best
            algorithm = 'constrained-exhaustive'
            proven = True
        else:
            # Bound both beam width and outgoing alternatives as routes grow.
            width = 8 if count > 30 else 16
            beam = [([], set(range(1,count+1)), 0., 0)]
            for _ in range(count):
                candidates = []
                for prefix, remaining, value, current in beam:
                    for node in sorted(remaining, key=lambda node:(costs[current][node], node))[:width]:
                        path = prefix+[node]
                        if evaluate(path)['feasible']:
                            candidates.append((path, remaining-{node}, value+costs[current][node], node))
                candidates.sort(key=lambda item:(item[2], item[0]))
                beam = candidates[:width]
                if not beam:
                    break
            if beam and len(beam[0][0]) == count:
                seed = min((b[0] for b in beam), key=lambda order:(score(order), order))
                report = evaluate(seed)
            algorithm, proven = f'bounded-beam-{width}x{width}', False
    report.update(algorithm=algorithm, optimality_proven=bool(proven and report['feasible']),
                  infeasibility_proven=bool(proven and not report['feasible']),
                  feasibility='VIOLATED' if not report['feasible'] else 'PARTIALLY_VERIFIED' if report['warnings'] else 'VERIFIED')
    if optimize and not report['feasible'] and not proven:
        report['warnings'].append('Busca heurística limitada não encontrou sequência viável; não comprova inexistência de solução.')
    return seed, report
