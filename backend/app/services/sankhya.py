"""Read-only Sankhya Gateway integration. Optional cargo units require validation."""

import re


def invoice_lookup_query(invoice_number: str) -> str:
    """Find sales only; the invoice number may still match several companies."""
    number = str(invoice_number).strip()
    if not re.fullmatch(r"[0-9]{1,18}", number):
        raise ValueError("Número da nota deve conter de 1 a 18 dígitos.")

    return (
        "SELECT NUNOTA, NUMNOTA, CODEMP, SERIENOTA, DTNEG, CODPARC, "
        "CODCONTATO, CODCONTATOENTREGA FROM TGFCAB "
        f"WHERE NUMNOTA = {int(number)} AND TIPMOV = 'V' "
        "ORDER BY DTNEG DESC, NUNOTA DESC"
    )

import json
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from fastapi import HTTPException
from app.core.config import settings


def _post(path, data, headers):
    try:
        request = Request(settings.sankhya_base_url.rstrip('/') + path, data=data, headers=headers, method='POST')
        with urlopen(request, timeout=settings.sankhya_timeout_seconds) as response:
            raw = response.read(5_000_001)
        if len(raw) > 5_000_000:
            raise ValueError('Response too large')
        return json.loads(raw)
    except (OSError, ValueError) as exc:
        raise HTTPException(503, 'Falha ao consultar o Sankhya. Confira acesso, permissões e disponibilidade.') from exc


def query(sql):
    if not all((settings.sankhya_client_id, settings.sankhya_client_secret.get_secret_value(), settings.sankhya_token.get_secret_value())):
        raise HTTPException(503, 'Integração Sankhya não configurada no servidor.')
    auth = _post('/authenticate', urlencode({
        'grant_type': 'client_credentials', 'client_id': settings.sankhya_client_id,
        'client_secret': settings.sankhya_client_secret.get_secret_value(),
    }).encode(), {'Content-Type': 'application/x-www-form-urlencoded', 'X-Token': settings.sankhya_token.get_secret_value()})
    if not isinstance(auth, dict) or not isinstance(auth.get('access_token'), str) or not auth['access_token']:
        raise HTTPException(503, 'Autenticação Sankhya recusada.')
    result = _post('/gateway/v1/mge/service.sbr?serviceName=DbExplorerSP.executeQuery&outputType=json',
                   json.dumps({'serviceName': 'DbExplorerSP.executeQuery', 'requestBody': {'sql': sql}}).encode(),
                   {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + auth['access_token']})
    try:
        if str(result.get('status')) != '1':
            raise ValueError()
        body = result['responseBody']
        fields = [f['name'].upper() for f in body['fieldsMetadata']]
        rows = body['rows']
        if (len(fields) != len(set(fields)) or not isinstance(rows, list)
                or any(not isinstance(row, list) or len(row) != len(fields) for row in rows)):
            raise ValueError()
        return [dict(zip(fields, row)) for row in rows]
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise HTTPException(502, 'Resposta inválida do Sankhya ou consulta sem permissão.') from exc


def lookup_invoice(number):
    return lookup_invoices([number])


def lookup_invoices(numbers):
    if not 1 <= len(numbers) <= 100:
        raise HTTPException(422, 'Consulte de 1 a 100 números por lote')
    try:
        for number in numbers:
            invoice_lookup_query(number)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    selected = ','.join(str(int(n)) for n in dict.fromkeys(numbers))
    optional = ''
    for field, unit, alias in ((settings.sankhya_weight_field, settings.sankhya_weight_unit, 'PLANNING_WEIGHT'),
                                (settings.sankhya_volume_field, settings.sankhya_volume_unit, 'PLANNING_VOLUME')):
        if field and unit:
            if not re.fullmatch(r'[A-Z][A-Z0-9_]{0,29}', field):
                raise HTTPException(503, 'Campo de carga Sankhya inválido na configuração')
            optional += f', CAB.{field} AS {alias}'
    rows = query(f"""
        SELECT CAB.NUNOTA, CAB.NUMNOTA, CAB.CODEMP, CAB.SERIENOTA,
               CAB.QTDVOL, PAR.NOMEPARC, ENDR.TIPO, ENDR.NOMEEND,
               COALESCE(CTT.NUMEND, PAR.NUMEND) AS NUMEND,
               COALESCE(CTT.COMPLEMENTO, PAR.COMPLEMENTO) AS COMPLEMENTO,
               BAI.NOMEBAI, CID.NOMECID, UFS.UF,
               COALESCE(CTT.CEP, PAR.CEP) AS CEP {optional}
        FROM TGFCAB CAB
        JOIN TGFPAR PAR ON PAR.CODPARC = CAB.CODPARC
        LEFT JOIN TGFCTT CTT ON CTT.CODPARC = CAB.CODPARC
            AND CTT.CODCONTATO = CAB.CODCONTATOENTREGA
        LEFT JOIN TSIEND ENDR ON ENDR.CODEND = COALESCE(CTT.CODEND, PAR.CODEND)
        LEFT JOIN TSIBAI BAI ON BAI.CODBAI = COALESCE(CTT.CODBAI, PAR.CODBAI)
        LEFT JOIN TSICID CID ON CID.CODCID = COALESCE(CTT.CODCID, PAR.CODCID)
        LEFT JOIN TSIUFS UFS ON UFS.CODUF = CID.UF
        WHERE CAB.NUMNOTA IN ({selected}) AND CAB.TIPMOV = 'V'
        ORDER BY CAB.DTNEG DESC, CAB.NUNOTA DESC
    """)
    invoices = []
    for row in rows:
        if not isinstance(row, dict) or any(row.get(k) is None or not str(row[k]).strip() for k in ('NUMNOTA', 'NUNOTA', 'CODEMP')):
            raise HTTPException(502, 'Resposta Sankhya sem identificação completa da nota fiscal.')
        try:
            quantity = Decimal(str(row.get('QTDVOL')))
            volumes = int(quantity) if quantity.is_finite() and quantity == quantity.to_integral_value() and 0 < quantity <= 1000000 else None
        except (InvalidOperation, ValueError, OverflowError):
            volumes = None
        street = ' '.join(str(row[k]).strip() for k in ('TIPO', 'NOMEEND') if row.get(k))
        address = ', '.join(str(v).strip() for v in [street, *[row.get(k) for k in ('NUMEND', 'COMPLEMENTO', 'NOMEBAI', 'NOMECID', 'UF', 'CEP')]] if v is not None and str(v).strip())
        if not row.get('NOMEEND') or not row.get('NOMECID'):
            address = ''
        invoices.append({'number': str(row['NUMNOTA']), 'external_id': str(row['NUNOTA']),
                         'company': str(row['CODEMP']), 'series': str(row.get('SERIENOTA') or ''),
                         'partner': str(row.get('NOMEPARC') or ''), 'volumes': volumes,
                         'address': address, 'source': 'SANKHYA',
                         'weight_kg': cargo_value(row.get('PLANNING_WEIGHT'), settings.sankhya_weight_unit, {'kg':1, 'g':.001, 't':1000}) if settings.sankhya_weight_field else None,
                         'volume_m3': cargo_value(row.get('PLANNING_VOLUME'), settings.sankhya_volume_unit, {'m3':1, 'cm3':.000001, 'l':.001}) if settings.sankhya_volume_field else None,
                         'field_sources': {key:'SANKHYA' for key,value in {'volumes':volumes, 'address':address or None, 'partner':row.get('NOMEPARC')}.items() if value is not None},
                         'cargo_unit_validation': 'CONFIGURED' if settings.sankhya_weight_field and settings.sankhya_weight_unit and settings.sankhya_volume_field and settings.sankhya_volume_unit else 'PENDING'})
    for invoice in invoices:
        for field in ('weight_kg', 'volume_m3'):
            if invoice[field] is not None:
                invoice['field_sources'][field] = 'SANKHYA'
    return invoices


def cargo_value(value, unit, factors):
    if unit not in factors or value is None or isinstance(value, bool):
        return None
    try:
        number = Decimal(str(value)) * Decimal(str(factors[unit]))
        result = float(number)
        from math import isfinite
        return result if number.is_finite() and number >= 0 and isfinite(result) else None
    except (InvalidOperation, ValueError, OverflowError):
        return None
