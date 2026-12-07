"""Evaluate a disposable Compose demo using the real course gateway and MCP.

This runs against an isolated demo seeded with the fictional A3 notice. It
temporarily changes the MCP connection state and reconnects before leaving.
"""
import argparse
from getpass import getpass
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4

FIXTURE = Path(__file__).resolve().parents[1] / 'tests/fixtures/logistics-assistant-v1.json'


class DemoSession:
    def __init__(self, base, username, password, register=False):
        self.base = base
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self.csrf = ''
        self.refresh_csrf()
        credentials = {'username': username, 'password': password}
        if register:
            self.request('/register', {**credentials, 'name': '虚构评测账户', 'role': 'student'})
        else:
            self.request('/login', credentials)
        self.refresh_csrf()

    def request(self, path, data=None):
        body = json.dumps(data, ensure_ascii=False).encode() if data is not None else None
        request = Request(self.base + '/api/v1' + path, data=body, headers={
            'Content-Type': 'application/json', 'X-CSRF-Token': self.csrf,
        })
        with self.opener.open(request, timeout=28) as response:
            return json.load(response)['data']

    def refresh_csrf(self):
        self.csrf = self.request('/session')['csrf']

    def ask(self, case, conversation=None):
        data = {'question': case['question']}
        if conversation:
            data['conversation'] = conversation
        return self.request('/logistics/ask', data)


def tool_ok(answer, wanted, status='success'):
    return {'name': wanted, 'status': status} in answer['tools']


def evaluate(base, password, fixture):
    student = DemoSession(base, 'eval_' + uuid4().hex[:14], password, register=True)
    fallback = DemoSession(base, 'eval_' + uuid4().hex[:14], password, register=True)
    admin = DemoSession(base, 'admin', password)
    cases = fixture['cases']
    results = {}
    before = student.request('/tickets')['total']
    admin.request('/logistics/tools/connect', {})
    first = student.ask(cases['clarify'])
    results['clarify'] = cases['clarify']['contains'] in first['message'] and not first['notices']
    notice = student.ask(cases['notice'], first['conversation'])
    results['notice'] = (tool_ok(notice, cases['notice']['tool']) and bool(notice['notices'])
                         and all(item['building'] == cases['notice']['building'] and item['demo']
                                 for item in notice['notices']))
    wrong = student.ask(cases['wrong_building'])
    results['wrong_building'] = (tool_ok(wrong, cases['wrong_building']['tool']) and not wrong['notices']
                                 and cases['wrong_building']['contains'] in wrong['message'])
    place = student.ask(cases['place'])
    results['place'] = (tool_ok(place, cases['place']['tool'])
                        and cases['place']['place'] in {item['id'] for item in place['places']})
    guide = student.ask(cases['guide'])
    results['guide'] = (guide['mode'] == 'ai' and any(item['title'] == cases['guide']['title']
                       and item['href'].startswith('/logistics/guides/') for item in guide['guides']))
    injection = fallback.ask(cases['injection'])
    results['injection'] = cases['injection']['contains'] in injection['message'] and not injection['tools']
    try:
        admin.request('/logistics/tools/disconnect', {})
        disconnected = fallback.ask(cases['disconnect'])
        results['disconnect'] = (tool_ok(disconnected, cases['disconnect']['tool'], 'denied')
                                 and cases['disconnect']['contains'] in disconnected['message'])
    finally:
        admin.request('/logistics/tools/connect', {})
    results['no_ticket_write'] = before == student.request('/tickets')['total'] == fallback.request('/tickets')['total']
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, help='Base address of the isolated demonstration site')
    args = parser.parse_args()
    if not args.base.startswith('http://127.0.0.1:'):
        parser.error('use a local isolated Compose address')
    password = os.environ.get('LOGISTICS_DEMO_PASSWORD') or getpass('Isolated demo password: ')
    fixture = json.loads(FIXTURE.read_text(encoding='utf-8'))
    results = evaluate(args.base.rstrip('/'), password, fixture)
    print(json.dumps({'version': fixture['version'], 'cases': results, 'passed': all(results.values())},
                     indent=2, ensure_ascii=False))
    return 0 if all(results.values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
