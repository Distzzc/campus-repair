"""Evaluate worker evidence selection on fictional reports from stdin."""
import json
import sys
from time import monotonic, sleep

from campus_repair.config import load_config
from campus_repair.services import timeline_summary
from campus_repair.services.repair_assist import SuggestionLimit


def evaluate_case(case, config):
    records = [{'id': index, 'created_at': '', **row}
               for index, row in enumerate(case['records'], 1)]
    return timeline_summary.choose_highlights(
        config, 1, SuggestionLimit(), case['category'], case['description'], records,
    )[0]


def main():
    suite = json.load(sys.stdin)
    if suite['version'] != timeline_summary.PROMPT_VERSION:
        raise SystemExit('Evaluation fixture version mismatch')
    config = load_config()
    results = []
    for case in suite['cases']:
        start = monotonic()
        highlights = evaluate_case(case, config)
        retried = highlights is None
        if retried:
            sleep(1)
            highlights = evaluate_case(case, config)
        selected = [] if highlights is None else [row['event_id'] for row in highlights]
        accepted = set(case['required']).issubset(selected) and not set(case['excluded']).intersection(selected)
        results.append({'case': case['id'], 'selected': selected, 'passed': accepted,
                        'retried': retried, 'seconds': round(monotonic() - start, 2)})
    score = sum(result['passed'] for result in results)
    passed = score >= suite['threshold']
    print(json.dumps({'version': suite['version'], 'model': config['AI_MODEL'], 'results': results,
                      'score': score, 'threshold': suite['threshold'], 'passed': passed}, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
