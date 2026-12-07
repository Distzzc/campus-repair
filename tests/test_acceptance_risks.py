"""Lesson 11 risk evidence for W03–W06, LI03/LI05 and LA05."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Barrier
from uuid import uuid4

from campus_repair.repositories import store
from test_workflow import csrf, portal, post, register, ticket_data, ticket_id


def concurrent_requests(app, client, path, requests, monkeypatch):
    """Release both requests immediately before they acquire a real SQLite write lock."""
    cookie = client.get_cookie('campus_session').value
    token = csrf(client)
    barrier = Barrier(len(requests))
    original = store.transaction

    @contextmanager
    def transaction():
        barrier.wait(timeout=5)
        with original():
            yield

    monkeypatch.setattr(store, 'transaction', transaction)

    def send(arguments):
        key, payload = arguments
        with app.test_client() as independent:
            independent.set_cookie('campus_session', cookie)
            response = post(independent, path, payload, key=key, token=token)
            return response.status_code, response.get_json()

    with ThreadPoolExecutor(max_workers=len(requests)) as pool:
        return list(pool.map(send, requests))


def test_W04_concurrent_idempotency_creates_exactly_one_ticket(portal, monkeypatch):
    client, _ = register(portal, 'parallel_student')
    key, payload = str(uuid4()), ticket_data()
    replies = concurrent_requests(portal, client, '/tickets', [(key, payload), (key, payload)], monkeypatch)
    assert [status for status, _ in replies] == [200, 200]
    first, second = [reply['data'] for _, reply in replies]
    assert first == second
    with portal.app_context():
        assert store.one('SELECT COUNT(*) AS n FROM tickets')['n'] == 1
        assert store.many('SELECT action FROM events') == [{'action': 'create'}]
        assert store.one('SELECT COUNT(*) AS n FROM idempotency')['n'] == 1


def test_W04_concurrent_old_version_cannot_append_twice(portal, monkeypatch):
    client, _ = register(portal, 'parallel_notes')
    identifier = ticket_id(client)
    notes = ['并发提交的第一条说明', '并发提交的第二条说明']
    requests = [(str(uuid4()), {'action': 'note', 'version': 1, 'note': note}) for note in notes]
    replies = concurrent_requests(portal, client, f'/tickets/{identifier}/actions', requests, monkeypatch)
    assert sorted(status for status, _ in replies) == [200, 409]
    failed = next(body for status, body in replies if status == 409)
    assert failed['error']['code'] == 'STATE_CONFLICT'
    with portal.app_context():
        assert store.one('SELECT version FROM tickets WHERE id=?', (identifier,))['version'] == 2
        stored = store.many("SELECT note FROM events WHERE ticket_id=? AND action='note'", (identifier,))
        assert len(stored) == 1 and stored[0]['note'] in notes
        assert store.one('SELECT COUNT(*) AS n FROM idempotency')['n'] == 2


def test_W04_transaction_rolls_back_ticket_event_and_replay_together(portal, monkeypatch):
    client, _ = register(portal, 'fault_student')
    token, key = csrf(client), str(uuid4())
    execute = store.execute

    def fail_after_writing_replay(sql, parameters=()):
        cursor = execute(sql, parameters)
        if sql.startswith('INSERT INTO idempotency'):
            assert store.connection().in_transaction
            for table in ('tickets', 'events', 'idempotency'):
                assert execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0] == 1
            raise RuntimeError('controlled failure before commit')
        return cursor

    with monkeypatch.context() as patch:
        patch.setattr(store, 'execute', fail_after_writing_replay)
        failure = post(client, '/tickets', ticket_data(), key=key, token=token)
    assert failure.status_code == 500
    assert 'controlled failure' not in failure.text
    with portal.app_context():
        for table in ('tickets', 'events', 'idempotency'):
            assert store.one(f'SELECT COUNT(*) AS n FROM {table}')['n'] == 0
    retried = post(client, '/tickets', ticket_data(), key=key, token=token)
    assert retried.status_code == 200
    assert post(client, '/tickets', ticket_data(), key=key, token=token).json['data'] == retried.json['data']
    with portal.app_context():
        for table in ('tickets', 'events', 'idempotency'):
            assert store.one(f'SELECT COUNT(*) AS n FROM {table}')['n'] == 1


def test_W03_LI05_LA05_authorization_resource_and_side_effect_matrix(portal):
    owner, _ = register(portal, 'matrix_owner')
    stranger, _ = register(portal, 'matrix_stranger')
    worker, _ = register(portal, 'matrix_worker', 'worker')
    admin, _ = register(portal, 'matrix_admin', 'admin')
    identifier = ticket_id(owner)
    item = f'/api/v1/tickets/{identifier}'
    assert portal.test_client().get(item).status_code == 401
    assert owner.get(item).status_code == admin.get(item).status_code == 200
    assert stranger.get(item).status_code == worker.get(item).status_code == 403
    assert owner.get('/api/v1/tickets?page_size=999').status_code == 400
    assert owner.get('/api/v1/tickets/999999').status_code == 404
    for actor in (stranger, worker):
        attempt = post(actor, f'/tickets/{identifier}/actions',
                       {'action': 'note', 'version': 1, 'note': '无权限写入的虚构记录'})
        assert attempt.status_code == 403
    assert owner.get(item).json['data']['version'] == 1
    assert len(owner.get(item).json['data']['events']) == 1
    data = {'title': '隔离验收草稿', 'category': 'service', 'source': '虚构资料',
            'body': '未发布的验收说明只可由管理员访问。'}
    assert post(owner, '/logistics/guides', data).status_code == 403
    guide = post(admin, '/logistics/guides', data).json['data']['id']
    assert owner.get(f'/logistics/guides/{guide}').status_code == 404
    consultation = post(owner, '/logistics/ask', {'question': '28号楼的设施坏了'}).json['data']['conversation']
    other = post(stranger, '/logistics/ask', {'question': '继续查询', 'conversation': consultation})
    missing = post(stranger, '/logistics/ask', {'question': '继续查询', 'conversation': uuid4().hex})
    assert other.status_code == missing.status_code == 404
    assert other.json['error'] == missing.json['error']
    assert stranger.get('/api/v1/logistics/tools').status_code == 403


def test_W06_LI03_indexed_queries_for_scoped_read_paths(portal, monkeypatch):
    student, _ = register(portal, 'indexed_student')
    worker, _ = register(portal, 'indexed_worker', 'worker')
    ticket_id(student)
    seen = []
    original = store.many

    def query(sql, values=()):
        if 'FROM tickets t JOIN' in sql or 'FROM logistics_notices' in sql:
            explain = store.connection().execute('EXPLAIN QUERY PLAN ' + sql, values)
            seen.extend(row['detail'] for row in explain)
        return original(sql, values)

    monkeypatch.setattr(store, 'many', query)
    assert student.get('/api/v1/tickets').status_code == 200
    assert worker.get('/api/v1/tickets').status_code == 200
    assert student.get('/logistics/notices?building=28').status_code == 200
    for index in ('tickets_owner', 'tickets_assignee', 'logistics_notice_scope'):
        assert any('SEARCH' in step and index in step for step in seen), seen
    assert not any(step.startswith(('SCAN t', 'SCAN logistics_notices')) for step in seen), seen
