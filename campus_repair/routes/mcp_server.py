"""Private Streamable HTTP endpoint for the Yanyuan read-only tools."""
import hmac
import json
import os
import sqlite3

from flask import Flask, jsonify, request
from campus_repair.repositories.logistics_data import read_only
from campus_repair.services.logistics_tools import PROTOCOL, TOOLS, TOOL_NAMES, execute


def rpc_error(code, message, identifier=None, status=200):
    return jsonify(jsonrpc='2.0', id=identifier, error={'code': code, 'message': message}), status


def create_mcp_app(config=None):
    app = Flask(__name__, static_folder=None)
    settings = {'DATABASE_PATH': os.environ.get('DATABASE_PATH', '/data/campus-repair.sqlite3'),
                'MCP_AUTH_TOKEN': os.environ.get('MCP_AUTH_TOKEN', ''),
                'DEMO_MODE': os.environ.get('DEMO_MODE') == 'true',
                'MAX_CONTENT_LENGTH': 16 * 1024,
                'TRUSTED_HOSTS': ['service-mcp', 'localhost', '127.0.0.1']}
    app.config.update(settings if config is None else {**settings, **config})

    @app.get('/health')
    def health():
        try:
            with read_only(app.config['DATABASE_PATH']) as db:
                db.execute('SELECT id FROM logistics_notices LIMIT 1').fetchone()
        except sqlite3.Error:
            return jsonify(status='unavailable'), 503
        return jsonify(status='ok')

    @app.route('/mcp', methods=['GET', 'POST'])
    def endpoint():
        if 'Origin' in request.headers:
            return rpc_error(-32600, 'Invalid origin', status=403)
        token = app.config['MCP_AUTH_TOKEN']
        if not token or not hmac.compare_digest(request.headers.get('Authorization', '').encode(),
                                                f'Bearer {token}'.encode()):
            return rpc_error(-32600, 'Authentication required', status=401)
        if request.method == 'GET':
            return '', 405, {'Allow': 'POST'}
        if request.content_length is not None and request.content_length > 16 * 1024:
            return rpc_error(-32600, 'Request too large', status=413)
        if not request.accept_mimetypes.accept_json or not request.accept_mimetypes['text/event-stream']:
            return rpc_error(-32600, 'Unsupported Accept', status=406)
        try:
            message = request.get_json(silent=True)
        except (ValueError, RecursionError):
            message = None
        if not isinstance(message, dict) or message.get('jsonrpc') != '2.0':
            return rpc_error(-32600, 'Invalid request', status=400)
        method, identifier = message.get('method'), message.get('id')
        if identifier is not None and type(identifier) not in (str, int):
            return rpc_error(-32600, 'Invalid identifier', status=400)
        params = message.get('params', {})
        if not isinstance(method, str) or not isinstance(params, dict):
            return rpc_error(-32602, 'Invalid parameters', identifier)
        if method != 'initialize' and request.headers.get('MCP-Protocol-Version', PROTOCOL) != PROTOCOL:
            return rpc_error(-32602, 'Unsupported protocol version', identifier, 400)
        if method == 'notifications/initialized' and 'id' not in message:
            return '', 202
        if identifier is None:
            return rpc_error(-32600, 'Request identifier required', status=400)
        if method == 'initialize':
            if not isinstance(params.get('protocolVersion'), str):
                return rpc_error(-32602, 'Protocol version required', identifier)
            result = {'protocolVersion': PROTOCOL, 'capabilities': {'tools': {}},
                      'serverInfo': {'name': 'yanyuan-logistics', 'version': '1.0.0'}}
        elif method == 'tools/list':
            result = {'tools': TOOLS}
        elif method == 'tools/call':
            name, args = params.get('name'), params.get('arguments')
            if not isinstance(name, str) or name not in TOOL_NAMES:
                return rpc_error(-32602, 'Unknown tool', identifier)
            try:
                with read_only(app.config['DATABASE_PATH']) as db:
                    items = execute(name, args, app.config['DEMO_MODE'], db)
            except ValueError:
                return rpc_error(-32602, 'Invalid tool arguments', identifier)
            except sqlite3.Error:
                return rpc_error(-32603, 'Tool unavailable', identifier)
            result = {'content': [{'type': 'text', 'text': json.dumps(items, ensure_ascii=False)}],
                      'structuredContent': {'items': items}, 'isError': False}
        elif method == 'ping':
            result = {}
        else:
            return rpc_error(-32601, 'Method not found', identifier)
        return jsonify(jsonrpc='2.0', id=identifier, result=result)

    return app
