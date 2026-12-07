"""Measure scoped Flask reads against a fresh SQLite fixture with four clients."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import io
import json
from math import ceil
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import time

from campus_repair import create_app
from campus_repair.migration import migrate
from campus_repair.repositories import store
from campus_repair.services import accounts

WORKERS = 4
REQUESTS_PER_WORKER = 60
TICKET_COUNT = 960
MAX_P95_MS = 120
MIN_REQUESTS_PER_SECOND = 30


def seed(app):
    with app.app_context():
        with store.transaction():
            db = store.connection()
            db.executemany('INSERT INTO users(id,username,name,password_hash,role) VALUES (?,?,?,?,?)',
                           ((actor, f'benchmark_{actor}', '虚构压测学生', 'unused-fixture', 'student')
                            for actor in range(1, WORKERS + 1)))
            db.executemany('''INSERT INTO tickets(owner_id,title,location,original_description,description,
                category,priority) VALUES (?,?,?,?,?,?,?)''',
                ((actor % WORKERS + 1, f'虚构工单 {actor}', '隔离压测楼',
                  '虚构设施状态描述', '虚构设施状态描述', '其他', 'normal') for actor in range(TICKET_COUNT)))
            now = int(time.time())
            db.executemany('''INSERT INTO logistics_notices
                (title,category,building,body,source,source_url,starts,ends,published)
                VALUES (?,?,?,?,?,?,?,?,1)''',
                ((f'虚构公告 {index}', 'water', str(index % 10 + 24), '压测用公告。', '压测夹具', '',
                  now - 3600, now + 3600) for index in range(80)))
        return [accounts.create_session(actor)[0] for actor in range(1, WORKERS + 1)]


def measure(app, token):
    routes = ('/api/v1/tickets?page_size=20', '/logistics/notices?building=28')
    expected_total = TICKET_COUNT // WORKERS
    measurements = []
    with app.test_client() as client:
        client.set_cookie('campus_session', token)
        for number in range(REQUESTS_PER_WORKER):
            route = routes[number % len(routes)]
            started = time.perf_counter()
            response = client.get(route)
            measurements.append((time.perf_counter() - started) * 1000)
            if response.status_code != 200:
                raise RuntimeError(f'Benchmark route returned {response.status_code}')
            if number % len(routes) == 0 and response.json['data']['total'] != expected_total:
                raise RuntimeError('Benchmark returned a wrong owner count')
            if number % len(routes) == 1 and response.text.count('class="logistics-entry"') != 8:
                raise RuntimeError('Benchmark returned the wrong number of scoped notices')
    return measurements


def run():
    with TemporaryDirectory(prefix='campus-benchmark-') as directory:
        database = str(Path(directory) / 'benchmark.sqlite3')
        sqlite3.connect(database).close()
        local = {'APP_ENV': 'testing', 'DATABASE_PATH': database, 'DB_TIMEOUT_SECONDS': '2',
                 'AI_API_KEY': '', 'MCP_AUTH_TOKEN': '', 'DEMO_MODE': 'false'}
        migrate({**local, 'DB_TIMEOUT_SECONDS': 2})
        app = create_app(local)
        tokens = seed(app)
        # Resolve lazy templates before taking timestamps.
        with app.test_client() as warmup:
            warmup.set_cookie('campus_session', tokens[0])
            assert warmup.get('/logistics/notices?building=28').status_code == 200
        started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            timings = sorted(value for group in pool.map(lambda token: measure(app, token), tokens) for value in group)
        elapsed = time.perf_counter() - started
    p95 = timings[ceil(len(timings) * .95) - 1]
    throughput = len(timings) / elapsed
    return {'requests': len(timings), 'clients': WORKERS, 'tickets': TICKET_COUNT,
            'latency_p95_ms': round(p95, 2), 'requests_per_second': round(throughput, 2),
            'thresholds': {'max_p95_ms': MAX_P95_MS, 'min_requests_per_second': MIN_REQUESTS_PER_SECOND},
            'passed': p95 <= MAX_P95_MS and throughput >= MIN_REQUESTS_PER_SECOND}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with redirect_stdout(io.StringIO()):
        result = run()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
