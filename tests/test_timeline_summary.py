"""WS01–WS04: authorized worker timeline evidence and fallback."""
import json

import pytest

from campus_repair import course_gateway, create_app
from campus_repair.migration import migrate
from campus_repair.repositories import store
from test_workflow import act, post, register, ticket_id


@pytest.fixture
def portal(settings):
    migrate({**settings, 'DB_TIMEOUT_SECONDS': 1})
    return create_app({**settings, 'AI_API_KEY': 'isolated-summary-key',
                       'ADMIN_INVITE_CODE': 'isolated-admin-invitation',
                       'WORKER_INVITE_CODE': 'isolated-worker-invitation'})


@pytest.fixture
def actors(portal):
    return {role: register(portal, 'timeline_' + role, role)[0] for role in ('student', 'admin', 'worker')}


def detail(client, identifier):
    return client.get(f'/api/v1/tickets/{identifier}').json['data']


def assigned_ticket(actors, accept=True):
    identifier = ticket_id(actors['student'])
    worker = actors['worker'].get('/api/v1/session').json['data']['user']['id']
    assert act(actors['admin'], identifier, 'assign', assignee_id=worker).status_code == 200
    if accept:
        assert act(actors['worker'], identifier, 'accept').status_code == 200
    return identifier


def summarize(worker, identifier, **extra):
    return post(worker, f'/tickets/{identifier}/timeline-summary', extra)


def envelope(picks):
    return {'choices': [{'message': {'content': json.dumps({'highlights': picks})}}]}


def test_WS01_selected_highlights_are_local_quotes_and_read_only(actors, monkeypatch):
    identifier = assigned_ticket(actors)
    worker = actors['worker']
    note = '现场检查发现水龙头滴水，示例工号876543210，联系 test@example.test。'
    assert act(worker, identifier, 'note', note=note).status_code == 200
    assert act(actors['student'], identifier, 'note', note='学生补充，水龙头漏水。').status_code == 200
    before = detail(worker, identifier)

    def chat(payload, key, _timeout):
        assert not store.connection().in_transaction
        assert key == 'isolated-summary-key'
        text = payload['messages'][1]['content']
        assert all(sensitive not in text for sensitive in (
            'test@example.test', '876543210', '示例工号', '现场检查发现', '宿舍3栋', '学生补充',
        ))
        data = json.loads(text)
        assert data['category'] == '水电'
        assert data['records'] == [{'ref': 1, 'action': 'note', 'work': ['现场检查'], 'faults': ['水龙头滴水']}]
        return envelope([1])

    monkeypatch.setattr(course_gateway, 'chat', chat)
    response = summarize(worker, identifier)
    assert response.status_code == 200
    assert response.headers['Cache-Control'] == 'no-store'
    result = response.json['data']
    assert result['mode'] == 'ai'
    assert result['report'] == before['description']
    assert result['progress']['label'].startswith('正在处理')
    assert result['highlights'] == [{'event_id': before['events'][-2]['id'], 'kind': 'note',
                                     'text': note, 'created_at': before['events'][-2]['created_at']}]
    assert detail(worker, identifier) == before


def test_WS02_denies_roles_other_worker_bad_csrf_and_extra_body(portal, actors, monkeypatch):
    monkeypatch.setattr(course_gateway, 'chat', lambda *_: pytest.fail('Unauthorized gateway call'))
    identifier = assigned_ticket(actors)
    another, _ = register(portal, 'other_worker', 'worker')
    assert summarize(portal.test_client(), identifier).status_code == 401
    for client in (actors['student'], actors['admin'], another):
        assert summarize(client, identifier).status_code == 403
    worker = actors['worker']
    assert post(worker, f'/tickets/{identifier}/timeline-summary', {}, token='invalid').status_code == 403
    assert summarize(worker, identifier, description='附加输入').status_code == 400
    assert summarize(worker, 99999).status_code == 404


def test_WS03_reopen_separates_rounds_and_current_confirmation(actors, monkeypatch):
    worker, student = actors['worker'], actors['student']
    identifier = assigned_ticket(actors, accept=False)
    pending = summarize(worker, identifier).json['data']
    assert pending['mode'] == 'empty' and pending['progress']['source']['kind'] == 'assign'
    assert act(worker, identifier, 'accept').status_code == 200
    assert act(worker, identifier, 'finish', note='第一轮水龙头已恢复正常。').status_code == 200
    assert act(student, identifier, 'reopen', note='过了五分钟又开始漏水。').status_code == 200

    def chat(payload, *_):
        rows = json.loads(payload['messages'][1]['content'])['records']
        assert rows[0]['work'] == ['复测']
        return envelope([row['ref'] for row in rows])

    monkeypatch.setattr(course_gateway, 'chat', chat)
    reopened = summarize(worker, identifier).json['data']
    assert reopened['mode'] == 'empty' and not reopened['highlights']
    assert reopened['progress']['source']['text'] == '过了五分钟又开始漏水。'
    assert act(worker, identifier, 'note', note='复测确认水龙头仍然漏水。').status_code == 200
    assert act(worker, identifier, 'finish', note='第二轮更换阀芯后出水正常。').status_code == 200
    confirm = summarize(worker, identifier).json['data']
    assert confirm['mode'] == 'ai' and '等待学生确认' in confirm['progress']['label']
    assert confirm['progress']['source']['text'].startswith('第二轮')
    assert [entry['kind'] for entry in confirm['highlights']] == ['note', 'finish']
    assert act(student, identifier, 'confirm').status_code == 200
    completed = summarize(worker, identifier).json['data']
    assert completed['progress']['label'] == '学生已确认完成。'
    assert completed['progress']['source']['kind'] == 'confirm'
    assert all('第一轮' not in entry['text'] for entry in completed['highlights'])


@pytest.mark.parametrize('picks', [[99], [True], [1, 1], [], ['1']])
def test_WS04_invalid_model_output_falls_back_to_local_originals(actors, monkeypatch, picks):
    identifier = assigned_ticket(actors)
    worker = actors['worker']
    note = '现场检查水龙头，目前仍未恢复。'
    assert act(worker, identifier, 'note', note=note).status_code == 200
    monkeypatch.setattr(course_gateway, 'chat', lambda *_: envelope(picks))
    result = summarize(worker, identifier).json['data']
    assert result['mode'] == 'local'
    assert [entry['text'] for entry in result['highlights']] == [note]


@pytest.mark.parametrize('condition', ['disabled', 'timeout', 'quota', 'no_terms'])
def test_WS04_unavailable_ai_keeps_recent_records(actors, portal, monkeypatch, condition):
    identifier = assigned_ticket(actors)
    worker = actors['worker']
    calls = []

    def unavailable(*_):
        calls.append(True)
        raise course_gateway.GatewayError()

    monkeypatch.setattr(course_gateway, 'chat', unavailable)
    note = '改约明天上午进场。' if condition == 'no_terms' else '复测仍有水龙头滴水。'
    assert act(worker, identifier, 'note', note=note).status_code == 200
    if condition == 'disabled':
        portal.config['AI_API_KEY'] = ''
    if condition == 'quota':
        user_id = worker.get('/api/v1/session').json['data']['user']['id']
        for _ in range(5):
            portal.extensions['ai_suggestion_limit'].consume(user_id)
    result = summarize(worker, identifier).json['data']
    assert result['mode'] == 'local'
    assert [row['text'] for row in result['highlights']] == [note]
    assert len(calls) == (1 if condition == 'timeout' else 0)
    assert worker.get('/health').status_code == 200


def test_WS04_bounded_records_and_excerpts(actors, monkeypatch):
    identifier = assigned_ticket(actors)
    worker = actors['worker']
    for index in range(10):
        note = f'复测第{index}次。' + '文字' * 120
        assert act(worker, identifier, 'note', note=note).status_code == 200

    def chat(payload, *_):
        rows = json.loads(payload['messages'][1]['content'])['records']
        assert len(rows) == 8
        raise course_gateway.GatewayError()

    monkeypatch.setattr(course_gateway, 'chat', chat)
    result = summarize(worker, identifier).json['data']
    assert len(result['highlights']) == 3
    assert [row['text'][:6] for row in result['highlights']] == ['复测第7次。', '复测第8次。', '复测第9次。']
    assert all(len(row['text']) == 181 and row['text'].endswith('…') for row in result['highlights'])


def test_WS03_version_change_during_summary_requests_refresh(actors, monkeypatch):
    identifier = assigned_ticket(actors)
    worker = actors['worker']
    assert act(worker, identifier, 'note', note='复测发现水龙头漏水。').status_code == 200

    def chat(*_):
        with store.transaction():
            store.execute('UPDATE tickets SET version=version+1 WHERE id=?', (identifier,))
        return envelope([1])

    monkeypatch.setattr(course_gateway, 'chat', chat)
    assert summarize(worker, identifier).status_code == 409
