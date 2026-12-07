"""AI01–AI04 exercised with an isolated database and controlled gateway."""
import json
import socket
from threading import Event, Lock

import pytest

from campus_repair import course_gateway, create_app
from campus_repair.config import ConfigurationError, load_config
from campus_repair.migration import migrate
from campus_repair.repositories import store
from campus_repair.services import repair_assist
from test_workflow import csrf, post, register

DESCRIPTION = '开了十几分钟还吹热风，遥控器都调到 18 度了。'
DRAFT = '遥控器已设为 18℃，设备运行十几分钟后仍吹出热风。'
PATH = '/tickets/assist'


@pytest.fixture
def portal(settings):
    migrate({**settings, 'DB_TIMEOUT_SECONDS': 1})
    return create_app({**settings, 'AI_API_KEY': 'isolated-model-test-key',
                       'ADMIN_INVITE_CODE': 'isolated-admin-invitation',
                       'WORKER_INVITE_CODE': 'isolated-worker-invitation'})


def gateway_envelope(draft=DRAFT, category='空调', missing=None):
    content = json.dumps({'draft': draft, 'category': category, 'missing': missing or []})
    return {'choices': [{'message': {'content': content}}]}


def mock_reply(monkeypatch, reply):
    monkeypatch.setattr(course_gateway, 'chat', lambda *_: reply)


def test_AI01_suggestion_is_read_only_and_original_is_saved(portal, monkeypatch):
    mock_reply(monkeypatch, gateway_envelope(missing=['frequency']))
    student, _ = register(portal, 'ai_student')
    before = student.get('/api/v1/tickets').json['data']['total']
    response = post(student, PATH, {'description': DESCRIPTION})
    assert response.status_code == 200
    assert response.headers['Cache-Control'] == 'no-store'
    assert response.json['data'] == {'draft': DRAFT, 'category': '空调',
                                     'hints': [repair_assist.FOLLOW_UPS['frequency']],
                                     'advice_topic': 'ac_not_cooling'}
    assert student.get('/api/v1/tickets').json['data']['total'] == before
    edited = DRAFT + '目前无法正常使用。'
    created = post(student, '/tickets', {
        'title': '虚构测试工单', 'location': '示例楼 3 楼', 'category': '空调',
        'description': edited, 'original_description': DESCRIPTION, 'priority': 'normal',
    })
    assert created.status_code == 200
    ticket_id = created.json['data']['id']
    detail = student.get(f'/api/v1/tickets/{ticket_id}').json['data']
    assert (detail['original_description'], detail['description'], detail['status']) == (
        DESCRIPTION, edited, 'waiting')


def test_AI02_authentication_csrf_role_input_and_quota(portal, monkeypatch):
    calls = []

    def chat(*args):
        calls.append(args)
        return gateway_envelope()

    monkeypatch.setattr(course_gateway, 'chat', chat)
    data = {'description': DESCRIPTION}
    assert post(portal.test_client(), PATH, data).status_code == 401
    student, _ = register(portal, 'ai_student')
    for role in ('admin', 'worker'):
        other, _ = register(portal, 'user_' + role, role)
        assert post(other, PATH, data).status_code == 403
    assert post(student, PATH, data, token='invalid').status_code == 403
    oversized = student.post('/api/v1' + PATH, json={'description': 'a' * 50000},
                             headers={'X-CSRF-Token': csrf(student)})
    assert oversized.status_code == 413
    for invalid in ({}, {'description': '太短'}, {'description': 3}, {'description': '测' * 3001},
                    {'description': '\ud800' + DESCRIPTION}, {**data, 'location': '虚构地点'}):
        assert post(student, PATH, invalid).status_code == 400
    assert not calls
    for _ in range(5):
        assert post(student, PATH, data).status_code == 200
    assert post(student, PATH, data).status_code == 429
    assert len(calls) == 5


@pytest.mark.parametrize(('field', 'value'), [
    ('AI_BASE_URL', 'http://ai-gateway.devops.hello1023.com/v1'),
    ('AI_BASE_URL', 'https://different.example/v1'),
    ('AI_TIMEOUT_SECONDS', '16'),
    ('AI_MODEL', 'course-embedding'),
    ('AI_API_KEY', 'invalid key with whitespace'),
])
def test_AI03_config_rejects_invalid_values_without_echo(settings, field, value):
    with pytest.raises(ConfigurationError) as raised:
        load_config({**settings, field: value})
    assert raised.value.field == field
    assert value not in str(raised.value)


def test_AI03_outbound_payload_is_minimized_and_outside_transaction(portal, monkeypatch, capsys):
    sensitive = ['13900000000', '1234567890', '3栋402室', 'student@example.test', 'fictional-secret']

    def chat(payload, key, timeout):
        assert not store.connection().in_transaction
        assert key == 'isolated-model-test-key'
        assert timeout == 8 and payload['model'] == 'course-chat'
        content = payload['messages'][1]['content']
        context = json.loads(content)
        assert set(context) == {'description', 'advice_topics'}
        assert context['advice_topics'] == []
        assert '402' not in content
        assert all(secret not in content for secret in sensitive)
        assert '插座从今早开始没电' in content
        return gateway_envelope(category='水电')

    monkeypatch.setattr(course_gateway, 'chat', chat)
    student, _ = register(portal, 'ai_student')
    response = post(student, PATH, {
        'description': '3栋402室插座从今早开始没电。电话：13900000000，学号：1234567890，student@example.test，密钥：fictional-secret。',
    })
    assert response.status_code == 200
    output = capsys.readouterr()
    assert all(secret not in response.text + output.out + output.err for secret in sensitive)


@pytest.mark.parametrize('address', ['127.0.0.1', '10.0.0.4', '169.254.169.254',
                                     '::1', 'fc00::1', 'fe80::1', '::ffff:127.0.0.1', 'ff02::1'])
def test_AI03_rejects_mixed_dns_results(monkeypatch, address):
    family = socket.AF_INET6 if ':' in address else socket.AF_INET
    monkeypatch.setattr(socket, 'getaddrinfo', lambda *args, **kwargs: [
        (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443)),
        (family, socket.SOCK_STREAM, 6, '', (address, 443)),
    ])
    with pytest.raises(course_gateway.GatewayError):
        course_gateway.public_addresses()


def test_AI03_connect_uses_prevalidated_numeric_address(monkeypatch):
    calls = []

    class FakeSocket:
        def settimeout(self, _timeout):
            pass

        def connect(self, address):
            calls.append(address)

    def resolve(host, port, **_options):
        assert (host, port) == ('ai-gateway.devops.hello1023.com', 443)
        calls.append(host)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]

    monkeypatch.setattr(socket, 'getaddrinfo', resolve)
    monkeypatch.setattr(socket, 'socket', lambda *_args: FakeSocket())
    course_gateway.connect_public(course_gateway.monotonic() + 1)
    assert calls == ['ai-gateway.devops.hello1023.com', ('8.8.8.8', 443)]


def test_AI03_transport_rejects_redirect_and_keeps_tls_hostname(monkeypatch):
    calls = []

    class FakeTLS:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def settimeout(self, _seconds):
            pass

        def wrap_socket(self, _sock, *, server_hostname):
            calls.append(server_hostname)
            return self

    class Redirect(FakeTLS):
        status = 307

    class Connection:
        def request(self, method, path, _payload, _headers):
            calls.append((method, path))

        def getresponse(self):
            return Redirect()

        def close(self):
            pass

    monkeypatch.setattr(course_gateway, 'connect_public', lambda _: FakeTLS())
    monkeypatch.setattr(course_gateway.ssl, 'create_default_context', FakeTLS)
    monkeypatch.setattr(course_gateway, 'HTTPSConnection', lambda *_args, **_kwargs: Connection())
    with pytest.raises(course_gateway.GatewayError):
        course_gateway.exchange(b'{}', 'fixture-only-key', course_gateway.monotonic() + 1)
    assert calls == ['ai-gateway.devops.hello1023.com', ('POST', '/v1/chat/completions')]


@pytest.mark.parametrize('reply', [
    {},
    {'choices': [{'message': {'content': 'gateway output was not JSON'}}]},
    gateway_envelope(category='超出枚举'),
    gateway_envelope(missing=['unknown']),
    gateway_envelope(draft='请联系测试邮箱 student@example.test 处理报修'),
])
def test_AI03_AI04_invalid_model_output(portal, monkeypatch, reply):
    mock_reply(monkeypatch, reply)
    student, _ = register(portal, 'ai_student')
    response = post(student, PATH, {'description': DESCRIPTION})
    assert response.status_code == 503
    assert response.json['error']['code'] == 'AI_UNAVAILABLE'


def test_AI04_transport_limits_caller_wait(monkeypatch):
    release = Event()
    slot = Lock()

    def stall(*_args):
        release.wait(2)
        return {}

    monkeypatch.setattr(course_gateway, 'GATEWAY_SLOT', slot)
    monkeypatch.setattr(course_gateway, 'exchange', stall)
    start = course_gateway.monotonic()
    try:
        with pytest.raises(course_gateway.GatewayError):
            course_gateway.chat({}, 'fixture-only-key', 0.05)
        assert course_gateway.monotonic() - start < 1
    finally:
        release.set()
        # Let the worker release its test lock before monkeypatch restores the real one.
        assert slot.acquire(timeout=1)
        slot.release()


@pytest.mark.parametrize('disabled', [False, True])
def test_AI04_unavailable_gateway_does_not_block_manual_report(portal, monkeypatch, disabled):
    portal.config['AI_API_KEY'] = '' if disabled else 'fixture-only-key'

    def unavailable(*_args):
        raise course_gateway.GatewayError('private fixture detail')

    monkeypatch.setattr(course_gateway, 'chat', unavailable)
    student, _ = register(portal, 'ai_student')
    response = post(student, PATH, {'description': DESCRIPTION})
    assert response.status_code == 503 and 'private fixture detail' not in response.text
    assert student.get('/health').status_code == 200
    assert post(student, '/tickets', {'title': '虚构故障示例', 'location': '虚构教学楼',
                'category': '空调', 'description': DESCRIPTION, 'priority': 'normal'}).status_code == 200


def test_AI03_transport_accepts_body_when_response_closes_connection(monkeypatch):
    from contextlib import nullcontext
    from io import BytesIO

    body = BytesIO(b'{"fixture": true}')

    class TLS:
        def settimeout(self, _seconds):
            assert not body.closed, 'Socket belongs to a closed response'

    class Response:
        status = 200

        def isclosed(self):
            return body.closed

        def read1(self, size):
            content = body.read(size)
            body.close()
            return content

    class Connection:
        def request(self, *_args):
            pass

        def getresponse(self):
            return nullcontext(Response())

        def close(self):
            pass

    class Context:
        def wrap_socket(self, _sock, **_options):
            return nullcontext(TLS())

    monkeypatch.setattr(course_gateway, 'connect_public', lambda _: nullcontext(TLS()))
    monkeypatch.setattr(course_gateway.ssl, 'create_default_context', Context)
    monkeypatch.setattr(course_gateway, 'HTTPSConnection', lambda *_args, **_kwargs: Connection())
    assert course_gateway.exchange(b'{}', 'fixture-only-key', course_gateway.monotonic() + 1) == {'fixture': True}


def test_AI01_filters_duplicate_hints_and_suggests_missing_impact():
    source = '今天上午看到水龙头关闭后一直滴水。'
    result = repair_assist.validate_suggestion(
        gateway_envelope(draft=source, category='水电', missing=['discovery_time', 'frequency']), source, [])
    assert result['hints'] == [repair_assist.FOLLOW_UPS['impact']]
