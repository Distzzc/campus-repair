"""Reviewed student advice and matching for the repair assistant."""
import json
from pathlib import Path
import re
import unicodedata

with (Path(__file__).parents[1] / 'static' / 'repair-advice.json').open(encoding='utf-8') as catalog_file:
    CATALOG = json.load(catalog_file)

def alternatives(terms):
    return '(?:' + '|'.join(re.escape(term) for term in sorted(set(terms), key=len, reverse=True)) + ')'


TOPIC_TERMS = alternatives(term for card in CATALOG['cards'] for group in card['groups'] for term in group)
NEGATIVE_LIST = re.compile(alternatives(CATALOG['negative_prefixes']) + TOPIC_TERMS +
                           f'(?:{alternatives(CATALOG["negative_joiners"])}{TOPIC_TERMS})*')


def matching_cards(description):
    source = re.sub(r'\s+', '', unicodedata.normalize('NFKC', description)).casefold()
    source = NEGATIVE_LIST.sub('。', source)
    return [
        card for card in CATALOG['cards']
        if not any(term in source for term in card['exclude'])
        and all(any(term in source for term in group) for group in card['groups'])
    ]


def selected_topic(cards, suggested):
    if not cards:
        return None
    if cards[0]['urgent']:
        return cards[0]['id']
    if isinstance(suggested, str) and any(card['id'] == suggested for card in cards):
        return suggested
    return cards[0]['id']
