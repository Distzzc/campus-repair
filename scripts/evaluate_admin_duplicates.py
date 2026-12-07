"""Review the course model against the versioned, fictional duplicate cases."""
import json
import sys
from time import monotonic, sleep

from campus_repair.config import load_config
from campus_repair.services import duplicate_check
from campus_repair.services.repair_assist import SuggestionLimit


def evaluate_case(case, config):
    target = duplicate_check.fault_signals({'title': '', 'description': case['target']})
    candidates = [{
        'id': index,
        'title': '',
        'location': '',
        'status': 'waiting',
        'created_at': '',
        'same_site': row['same_site'],
        'signals': duplicate_check.fault_signals({'title': '', 'description': row['description']}),
    } for index, row in enumerate(case['candidates'], 1)]
    return duplicate_check.compare(config, 1, SuggestionLimit(), case['category'], target, candidates)


def main():
    suite = json.load(sys.stdin)
    if suite['version'] != duplicate_check.PROMPT_VERSION:
        raise SystemExit('Evaluation fixture version mismatch')
    config = load_config()
    results = []
    for case in suite['cases']:
        start = monotonic()
        items, _notice = evaluate_case(case, config)
        retried = items is None
        if retried:
            sleep(1)
            items, _notice = evaluate_case(case, config)
        matches = None if items is None else sorted(row['id'] for row in items)
        results.append({'case': case['id'], 'matches': matches, 'expected': case['expected'],
                        'retried': retried, 'seconds': round(monotonic() - start, 2)})
    scores = {
        'exact_matches': sum(result['matches'] == result['expected'] for result in results),
        'negative_cases': sum(result['matches'] == result['expected'] == [] for result in results),
    }
    passed = all(scores[key] >= value for key, value in suite['thresholds'].items())
    print(json.dumps({'version': suite['version'], 'model': config['AI_MODEL'], 'results': results,
                      'scores': scores, 'thresholds': suite['thresholds'], 'passed': passed}, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
