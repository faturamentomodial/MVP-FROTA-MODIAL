"""Resolve operational stops against the persisted planning snapshot."""


def invoice_destination(data, invoice):
    label = invoice.numero_nota
    if invoice.is_address_stop:
        if label.startswith('Tarefa #'):
            return next((p for p in data.get('task_stops', []) if label == f"Tarefa #{p.get('task_id')}"), None)
        if label.startswith('Parada '):
            try:
                index = int(label.split()[-1]) - 1
            except ValueError:
                return None
            addresses = data.get('addresses', [])
            return addresses[index] if 0 <= index < len(addresses) else None
        return None
    return next((n.get('destination') for n in data.get('invoices', []) if invoice_label(data, n) == label), None)


def invoice_key(note):
    import hashlib
    import json
    identity = ['NUNOTA', note['external_id']] if note.get('external_id') else [note['number'], note.get('company'), note.get('series')]
    return hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()[:24]


def invoice_label(data, note):
    number = note['number']
    if sum(n['number'] == number for n in data.get('invoices', [])) > 1:
        return f"{number[:50]} [{invoice_key(note)[:16]}]"
    return number


def invoice_kind(data, invoice):
    """Shared operational classification for the Central and trip costs."""
    point = invoice_destination(data, invoice) or {}
    note = next((n for n in data.get('invoices', []) if invoice_label(data, n) == invoice.numero_nota), {})
    if note.get('operation') == 'PICKUP' or point.get('pickup_volume') is not None or invoice.pickup_volume is not None:
        return 'COLETA'
    return 'PARADA' if invoice.is_address_stop else 'ENTREGA'
