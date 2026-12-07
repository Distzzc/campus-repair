"""Bounded HTTPS transport for the fixed course gateway."""
from concurrent.futures import Future
from http.client import HTTPException, HTTPSConnection
from ipaddress import ip_address
import json
import socket
import ssl
from threading import Lock, Thread
from time import monotonic

from campus_repair.config import COURSE_AI_HOST

MAX_RESPONSE_BYTES = 32 * 1024
GATEWAY_SLOT = Lock()


class GatewayError(Exception):
    """Safe failure signal for the assistant."""


def public_addresses():
    addresses = socket.getaddrinfo(COURSE_AI_HOST, 443, type=socket.SOCK_STREAM)
    if not addresses:
        raise GatewayError()
    for _family, _kind, _protocol, _name, address in addresses:
        ip = ip_address(address[0])
        if (not ip.is_global or ip.is_multicast or ip.is_reserved
                or getattr(ip, 'ipv4_mapped', None) or getattr(ip, 'is_site_local', False)):
            raise GatewayError()
    return sorted(addresses, key=lambda entry: entry[0] != socket.AF_INET)


def remaining(deadline):
    seconds = deadline - monotonic()
    if seconds <= 0:
        raise TimeoutError()
    return seconds


def connect_public(deadline):
    for family, kind, protocol, _name, address in public_addresses():
        sock = socket.socket(family, kind, protocol)
        try:
            sock.settimeout(min(2, remaining(deadline)))
            sock.connect(address)
        except OSError:
            sock.close()
            continue
        return sock
    raise GatewayError()


def exchange(payload, key, deadline):
    context = ssl.create_default_context()
    connection = HTTPSConnection(COURSE_AI_HOST, timeout=remaining(deadline), context=context)
    try:
        with connect_public(deadline) as sock:
            sock.settimeout(remaining(deadline))
            with context.wrap_socket(sock, server_hostname=COURSE_AI_HOST) as tls:
                tls.settimeout(remaining(deadline))
                connection.sock = tls
                connection.request(
                    'POST', '/v1/chat/completions', payload,
                    {'Authorization': f'Bearer {key}', 'Content-Type': 'application/json',
                     'Accept': 'application/json', 'Connection': 'close'},
                )
                with connection.getresponse() as response:
                    if response.status != 200:
                        raise GatewayError()
                    chunks = bytearray()
                    while len(chunks) <= MAX_RESPONSE_BYTES:
                        if response.isclosed():
                            return json.loads(chunks)
                        tls.settimeout(remaining(deadline))
                        chunk = response.read1(MAX_RESPONSE_BYTES + 1 - len(chunks))
                        if not chunk:
                            return json.loads(chunks)
                        chunks.extend(chunk)
                    raise GatewayError()
    finally:
        connection.close()


def chat(payload, key, timeout):
    """Bound the caller's wait even if the system DNS resolver stalls."""
    encoded = json.dumps(payload, ensure_ascii=False).encode()
    if not GATEWAY_SLOT.acquire(blocking=False):
        raise GatewayError()
    result = Future()
    deadline = monotonic() + timeout

    def run():
        try:
            response = exchange(encoded, key, deadline)
        except Exception as error:
            GATEWAY_SLOT.release()
            result.set_exception(error)
        else:
            GATEWAY_SLOT.release()
            result.set_result(response)

    try:
        Thread(target=run, daemon=True).start()
    except RuntimeError:
        GATEWAY_SLOT.release()
        raise GatewayError() from None
    try:
        return result.result(timeout=remaining(deadline))
    except (GatewayError, OSError, HTTPException, ValueError, RecursionError):
        raise GatewayError() from None
