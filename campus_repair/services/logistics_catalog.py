"""Reviewed Yanyuan place catalog and common location identifiers."""
from pathlib import Path
import json
import re

CATALOG = json.loads((Path(__file__).parents[1] / 'static' / 'logistics-places.json').read_text(encoding='utf-8'))
PLACES = {place['id']: place for place in CATALOG}
PLACE_GROUPS = {'service': '后勤服务', 'card': '校园卡', 'food': '食堂'}
NOTICE_GROUPS = {'water': '停水', 'power': '停电', 'network': '停网', 'construction': '施工维修'}
BUILDINGS = {'*': '整个燕园', 'lib': '图书馆', 'science-1': '理科一号楼', 'demo-a3': '演示楼 A3'}
BUILDINGS.update({str(number): f'{number}号楼' for number in range(1, 51)})


def clean_term(value):
    return re.sub(r'[\s_·-]+', '', value).casefold()


def find_places(query):
    needle = clean_term(query)
    if not needle:
        return []
    exact = [place for place in CATALOG if any(
        needle == clean_term(term) for term in (place['name'], *place['aliases'])
    )]
    if exact:
        return exact
    return [place for place in CATALOG if any(
        needle in clean_term(term) or clean_term(term) in needle
        for term in (place['name'], *place['aliases'], PLACE_GROUPS[place['group']])
    )][:8]


def identify_building(value, demo=False):
    compact = clean_term(value)
    if demo and ('a3' in compact or '演示楼' in compact):
        return 'demo-a3'
    if '理科一号楼' in compact or '理科1号楼' in compact:
        return 'science-1'
    if '图书馆' in compact:
        return 'lib'
    if '整个燕园' in compact or '全校区' in compact:
        return '*'
    match = re.search(r'(?<!\d)([1-9]|[1-4]\d|50)(?:号楼|号宿舍楼|号?栋|楼)(?!层)', compact)
    return match.group(1) if match else ''


def available_buildings(demo):
    return {key: label for key, label in BUILDINGS.items() if demo or key != 'demo-a3'}
