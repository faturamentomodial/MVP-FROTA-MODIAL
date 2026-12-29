"""Run from backend. Forbid external network even if a provider mock is missed."""
import ipaddress
import json
from pathlib import Path
import socket
import sys

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[1] / 'backend'))
denied = []
resolve = socket.getaddrinfo
connect = socket.socket.connect


def allowed(host):
    if host == 'localhost':
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def offline_resolve(host, *args, **kwargs):
    if not allowed(host):
        denied.append('external DNS blocked')
        raise OSError('Offline regression: external DNS blocked')
    return resolve(host, *args, **kwargs)


def offline_connect(sock, address):
    if isinstance(address, tuple) and not allowed(address[0]):
        denied.append('external connection blocked')
        raise OSError('Offline regression: external connection blocked')
    return connect(sock, address)


socket.getaddrinfo = offline_resolve
socket.socket.connect = offline_connect
import pytest
code = pytest.main(['-v', '--tb=short', '--junitxml=' + str(OUT / 'backend-completo.xml')])
(OUT / 'rede.json').write_text(json.dumps(dict(external_network='blocked', denied_attempts=len(denied), exit_code=code), indent=2), encoding='utf8')
sys.exit(code)
