"""Bounded client for the fixed, private Compose MCP listener."""
from http.client import HTTPConnection, HTTPException
import json
from time import monotonic

from campus_repair.course_gateway import remaining
from campus_repair.services.logistics_tools import PROTOCOL, TOOLS

HOST = 'service-mcp'
PORT = 8090
MAX_BYTES = 32 * 1024


class ToolUnavailable(Exception):
    """Safe signal for an unreachable or incompatible protocol endpoint."""


def exchange(token, method, params, deadline):
    if not token:
        raise ToolUnavailable()
    notification = method == 'notifications/initialized'
    message = {'jsonrpc': '2.0', 'method': method, 'params': params}
    if not notification:
        message['id'] = 1
    connection = None
    try:
        connection = HTTPConnection(HOST, PORT, timeout=min(1.5, remaining(deadline)))
        connection.request('POST', '/mcp', json.dumps(message).encode(), {
            'Authorization': f'Bearer {token}', 'Content-Type': 'application/json',
            'Accept': 'application/json, text/event-stream', 'MCP-Protocol-Version': PROTOCOL,
        })
        with connection.getresponse() as response:
            if notification and response.status == 202:
                return {}
            if response.status != 200:
                raise ToolUnavailable()
            data = bytearray()
            while len(data) <= MAX_BYTES:
                if connection.sock:
                    connection.sock.settimeout(min(1.5, remaining(deadline)))
                chunk = response.read1(MAX_BYTES + 1 - len(data))
                if not chunk:
                    break
                data.extend(chunk)
            if len(data) > MAX_BYTES:
                raise ToolUnavailable()
            value = json.loads(data)
            if (not isinstance(value, dict) or value.get('jsonrpc') != '2.0' or value.get('id') != 1
                    or not isinstance(value.get('result'), dict)):
                raise ToolUnavailable()
            return value['result']
    except (OSError, HTTPException, ValueError, RecursionError):
        raise ToolUnavailable() from None
    finally:
        if connection:
            connection.close()


def discover(token):
    deadline = monotonic() + 4
    initialized = exchange(token, 'initialize', {'protocolVersion': PROTOCOL, 'capabilities': {},
                                                 'clientInfo': {'name': 'campus-repair', 'version': '1.0.0'}}, deadline)
    if initialized.get('protocolVersion') != PROTOCOL:
        raise ToolUnavailable()
    exchange(token, 'notifications/initialized', {}, deadline)
    tools = exchange(token, 'tools/list', {}, deadline).get('tools')
    if not isinstance(tools, list) or len(tools) != len(TOOLS) or any(tool not in tools for tool in TOOLS):
        raise ToolUnavailable()
    return tools


def call(token, name, args, deadline):
    result = exchange(token, 'tools/call', {'name': name, 'arguments': args}, deadline)
    output = result.get('structuredContent')
    items = output.get('items') if isinstance(output, dict) else None
    if result.get('isError') is not False or not isinstance(items, list) or len(items) > 5:
        raise ToolUnavailable()
    if any(not valid_item(name, item) for item in items):
        raise ToolUnavailable()
    if len({item['id'] for item in items}) != len(items):
        raise ToolUnavailable()
    return items


def valid_item(name, item):
    if not isinstance(item, dict):
        return False
    if name == 'list_active_notices':
        return (set(item) == {'id', 'title', 'version'} and type(item['id']) is int and item['id'] > 0
                and type(item['version']) is int and item['version'] > 0
                and isinstance(item['title'], str) and 2 <= len(item['title']) <= 100)
    return (name == 'find_campus_place' and set(item) == {'id', 'name', 'location'}
            and all(isinstance(item[field], str) and 1 <= len(item[field]) <= 180
                    for field in ('id', 'name', 'location')))
