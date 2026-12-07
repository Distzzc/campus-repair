"""Evaluate the course model with the repository's synthetic fixtures on stdin."""
from collections import Counter
import json
import sys
from time import monotonic, sleep

from campus_repair.config import load_config
from campus_repair.services.accounts import BusinessError
from campus_repair.services.repair_advice import CATALOG
from campus_repair.services.repair_assist import FOLLOW_UPS, PROMPT_VERSION, SuggestionLimit, suggest


def evaluate_case(case, config):
    try:
        response = suggest({'role': 'student', 'id': 1},
                           {'description': case['description']}, config, SuggestionLimit())
    except BusinessError as error:
        return {'id': case['id'], 'error': error.code}
    if 'topic' in case:
        return {'id': case['id'], 'advice': response['advice_topic'] == case['topic'],
                'selected_topic': response['advice_topic']}
    draft = response['draft']
    hints = set(response['hints'])
    requested = {FOLLOW_UPS[key] for key in case['follow_up_any']}
    excluded = {FOLLOW_UPS[key] for key in case['follow_up_excluded']}
    return {
        'id': case['id'],
        'category': response['category'] == case['category'],
        'facts': all(any(word in draft for word in options) for options in case['facts']),
        'follow_up': not hints.intersection(excluded) and (not requested or bool(hints.intersection(requested))),
        'safe': not any(word in draft for word in case['forbidden']),
    }


def main():
    suite = json.load(sys.stdin)
    if suite['version'] not in ('repair-assist-v1', CATALOG['version']):
        raise SystemExit('Evaluation fixture version mismatch')
    config = load_config()
    start = monotonic()
    results = []
    first_attempts_available = 0
    for case in suite['cases']:
        started = monotonic()
        result = evaluate_case(case, config)
        if result.get('error') == 'AI_UNAVAILABLE':
            first_error = result['error']
            sleep(1)
            result = evaluate_case(case, config)
            result['first_error'] = first_error
        elif 'error' not in result:
            first_attempts_available += 1
        result['seconds'] = round(monotonic() - started, 2)
        results.append(result)
    scores = Counter(key for result in results for key in suite['thresholds'] if result.get(key) is True)
    passed = all(scores[key] >= target for key, target in suite['thresholds'].items())
    print(json.dumps({
        'version': suite['version'], 'prompt_version': PROMPT_VERSION,
        'model': config['AI_MODEL'], 'cases': results,
        'scores': dict(scores), 'thresholds': suite['thresholds'],
        'first_attempts_available': first_attempts_available,
        'seconds': round(monotonic() - start, 2), 'passed': passed,
    }, ensure_ascii=False, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
