"""AD01–AD04: admin duplicate review, privacy, and fail-open suggestions."""
import json

import pytest

from campus_repair import course_gateway, create_app
from campus_repair.migration import migrate
from campus_repair.repositories import store
from campus_repair.services import duplicate_check
from test_workflow import post, register

TARGET_DATE = '2026-10-06T12:00:00.000Z'


@pytest.fixture
def portal(settings):
    migrate({**settings, 'DB_TIMEOUT_SECONDS': 1})
    return create_app({**settings, 'AI_API_KEY': 'isolated-duplicate-key',
                       'ADMIN_INVITE_CODE': 'isolated-admin-invitation',
                       'WORKER_INVITE_CODE': 'isolated-worker-invitation'})


def add_ticket(student, portal, *, title='网络断网', description='无法上网并且校园网掉线。',
               location='示例公寓3栋 402室', category='网络', status='waiting',
               created_at=TARGET_DATE, demo=0):
    response = post(student, '/tickets', {'title': title, 'description': description,
                    'location': location, 'category': category, 'priority': 'normal'})
    assert response.status_code == 200
    identifier = response.json['data']['id']
    with portal.app_context(), store.transaction():
        store.execute('UPDATE tickets SET status=?,created_at=?,demo=? WHERE id=?',
                      (status, created_at, demo, identifier))
    return identifier


def review(admin, identifier, **extras):
    return post(admin, f'/tickets/{identifier}/duplicate-check', extras)


def envelope(matches):
    return {'choices': [{'message': {'content': json.dumps({'matches': matches})}}]}


def test_AD01_AD03_admin_matches_only_authorized_local_candidates(portal, monkeypatch):
    student, _ = register(portal, 'duplicate_reporter')
    admin, _ = register(portal, 'duplicate_admin', 'admin')
    target = add_ticket(student, portal, title='完整标题不要发送 网络断网',
                        description='校园网掉线，学号1234567890，请联系 fiction@example.test。')
    match = add_ticket(student, portal, title='连不上校园网', location='示例公寓·3号楼 502室',
                       description='校园网连不上，姓名例子，完整描述不要发送。')
    nearest = add_ticket(student, portal, location='示例公寓3栋 402室',
                         description='wi-fi能连，但是网页打不开。')
    add_ticket(student, portal, location='示例公寓4栋 402室')
    add_ticket(student, portal, location='示例公寓13栋 402室')
    add_ticket(student, portal, status='completed')
    add_ticket(student, portal, status='cancelled')
    add_ticket(student, portal, demo=1)
    add_ticket(student, portal, category='其他')
    add_ticket(student, portal, created_at='2026-10-08T12:00:00.001Z')
    boundary = add_ticket(student, portal, created_at='2026-10-04T12:00:00.000Z',
                          location='示例公寓3幢 403室')

    def chat(payload, key, _timeout):
        assert not store.connection().in_transaction
        assert key == 'isolated-duplicate-key'
        body = payload['messages'][1]['content']
        assert all(marker not in body for marker in (
            '完整标题', '完整描述', '示例公寓', '402', '502', '1234567890', 'fiction@example.test', '姓名',
        ))
        model_data = json.loads(body)
        assert set(model_data) == {'target', 'category', 'candidates'}
        assert len(model_data['candidates']) == 3
        assert model_data['candidates'][0]['same_site'] is True
        assert all(set(item) == {'candidate', 'signals', 'same_site'} for item in model_data['candidates'])
        selected = next(item['candidate'] for item in model_data['candidates']
                        if '连不上校园网' in item['signals'])
        return envelope([{'candidate': selected, 'reason': 'shared_outage'}])

    monkeypatch.setattr(course_gateway, 'chat', chat)
    before = admin.get(f'/api/v1/tickets/{target}').json['data']
    response = review(admin, target)
    assert response.status_code == 200
    assert response.headers['Cache-Control'] == 'no-store'
    result = response.json['data']
    assert result['mode'] == 'ai'
    assert [row['id'] for row in result['items']] == [match]
    assert result['items'][0]['reason'] == duplicate_check.REASONS['shared_outage']
    for identifier in (target, match, nearest, boundary):
        assert admin.get(f'/api/v1/tickets/{identifier}').status_code == 200
    assert admin.get(f'/api/v1/tickets/{target}').json['data'] == before


def test_AD02_checks_role_csrf_resource_and_empty_body(portal, monkeypatch):
    def unexpected(*_args):
        pytest.fail('Gateway should not be called')

    monkeypatch.setattr(course_gateway, 'chat', unexpected)
    student, _ = register(portal, 'duplicate_student')
    worker, _ = register(portal, 'duplicate_worker', 'worker')
    admin, _ = register(portal, 'duplicate_admin', 'admin')
    target = add_ticket(student, portal)
    assert review(portal.test_client(), target).status_code == 401
    assert review(student, target).status_code == 403
    assert review(worker, target).status_code == 403
    assert post(admin, f'/tickets/{target}/duplicate-check', {}, token='invalid').status_code == 403
    assert review(admin, target, location='示例').status_code == 400
    assert review(admin, 99999).status_code == 404


@pytest.mark.parametrize(('left', 'right'), [
    ('紫荆公寓·３栋 402室', '紫荆公寓3号楼501室'),
    ('明德教学楼3楼 走廊', '明德教学楼 2楼 301室'),
    ('图书馆2楼自习区', '图书馆 静阅区'),
    ('A座101室', 'Ａ座 201室'),
])
def test_AD03_building_markers(left, right):
    assert duplicate_check.building_key(duplicate_check.location_key(left)) == (
        duplicate_check.building_key(duplicate_check.location_key(right)))


@pytest.mark.parametrize('matches', [
    [{'candidate': 99, 'reason': 'same_symptom'}],
    [{'candidate': True, 'reason': 'same_symptom'}],
    [{'candidate': 1, 'reason': 'unexpected reason'}],
    [{'candidate': 1, 'reason': 'same_symptom'}, {'candidate': 1, 'reason': 'shared_outage'}],
])
def test_AD03_AD04_invalid_model_result_falls_back(portal, monkeypatch, matches):
    student, _ = register(portal, 'duplicate_student')
    admin, _ = register(portal, 'duplicate_admin', 'admin')
    target = add_ticket(student, portal)
    other = add_ticket(student, portal)
    monkeypatch.setattr(course_gateway, 'chat', lambda *_: envelope(matches))
    result = review(admin, target).json['data']
    assert result['mode'] == 'local'
    assert [row['id'] for row in result['items']] == [other]


def test_AD04_no_candidates_or_closed_or_no_signals_skip_gateway(portal, monkeypatch):
    def unexpected(*_args):
        pytest.fail('Gateway should not be called')

    monkeypatch.setattr(course_gateway, 'chat', unexpected)
    student, _ = register(portal, 'duplicate_student')
    admin, _ = register(portal, 'duplicate_admin', 'admin')
    target = add_ticket(student, portal)
    assert review(admin, target).json['data']['mode'] == 'empty'
    closed = add_ticket(student, portal, status='completed')
    assert review(admin, closed).json['data']['mode'] == 'closed'
    vague = add_ticket(student, portal, title='请求协助', description='东西感觉有异常希望师傅帮我看看。')
    result = review(admin, vague).json['data']
    assert result['mode'] == 'local'
    assert [item['id'] for item in result['items']] == [target]


@pytest.mark.parametrize('failure', ['disabled', 'timeout', 'quota'])
def test_AD04_gateway_failure_leaves_local_candidates_and_health(portal, monkeypatch, failure):
    student, _ = register(portal, 'duplicate_student')
    admin, _ = register(portal, 'duplicate_admin', 'admin')
    target = add_ticket(student, portal)
    other = add_ticket(student, portal)
    calls = []

    def unavailable(*_args):
        calls.append(True)
        raise course_gateway.GatewayError()

    monkeypatch.setattr(course_gateway, 'chat', unavailable)
    if failure == 'disabled':
        portal.config['AI_API_KEY'] = ''
    if failure == 'quota':
        admin_id = admin.get('/api/v1/session').json['data']['user']['id']
        for _ in range(5):
            portal.extensions['ai_suggestion_limit'].consume(admin_id)
    response = review(admin, target)
    result = response.json['data']
    assert response.status_code == 200
    assert result['mode'] == 'local' and [row['id'] for row in result['items']] == [other]
    assert len(calls) == (1 if failure == 'timeout' else 0)
    assert admin.get('/health').status_code == 200


def test_AD03_selects_at_most_five_candidates(portal, monkeypatch):
    student, _ = register(portal, 'duplicate_student')
    admin, _ = register(portal, 'duplicate_admin', 'admin')
    target = add_ticket(student, portal)
    for _ in range(7):
        add_ticket(student, portal)

    def chat(payload, *_args):
        assert len(json.loads(payload['messages'][1]['content'])['candidates']) == 5
        return envelope([])

    monkeypatch.setattr(course_gateway, 'chat', chat)
    assert review(admin, target).json['data']['mode'] == 'ai'
    assert review(admin, target).json['data']['items'] == []
