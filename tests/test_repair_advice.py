"""SA01–SA03: local advice, restricted model topics and safe priority."""
import json

import pytest

from campus_repair import course_gateway
from campus_repair.services.repair_advice import matching_cards, selected_topic
from test_repair_assist import PATH, gateway_envelope, portal
from test_workflow import post, register


@pytest.mark.parametrize(('description', 'expected'), [
    ('空调开了十几分钟还吹热风，设的是18度。', 'ac_not_cooling'),
    ('宿舍床板太短，想请后勤帮我看看能不能加长。', 'bed_extension'),
    ('走廊的地板瓷砖坏了，有几块翘边。', 'floor_tile_damage'),
    ('空调不制冷还有烧焦味，已经停止使用。', 'smoke_electrical'),
    ('床腿已经开裂松动，床板也想加长。', 'unstable_bed'),
    ('空调只吹风，没有焦味，也没有出现火花。', 'ac_not_cooling'),
    ('没有火花或者焦味，地砖碎了。', 'floor_tile_damage'),
    ('没有焦味，不过空调插座开始冒烟。', 'smoke_electrical'),
    ('空调不制冷但是不冒烟，只有风。', 'ac_not_cooling'),
    ('墙面瓷砖碎了，墙壁有裂缝。', None),
    ('电脑连得上校园网，但是网页打不开。', None),
    ('师傅检查确认空调没有不制冷，工作正常。', None),
])
def test_SA01_SA02_SA03_catalog_matching(description, expected):
    assert selected_topic(matching_cards(description), None) == expected


def model_reply(topic):
    reply = gateway_envelope()
    part = reply['choices'][0]['message']
    payload = json.loads(part['content'])
    part['content'] = json.dumps({**payload, 'advice_topic': topic}, ensure_ascii=False)
    return reply


def test_SA01_model_selects_an_allowed_topic_without_writing_ticket(portal, monkeypatch):
    def chat(payload, *_):
        context = json.loads(payload['messages'][1]['content'])
        assert [topic['id'] for topic in context['advice_topics']] == ['ac_not_cooling', 'bed_extension']
        return model_reply('bed_extension')

    monkeypatch.setattr(course_gateway, 'chat', chat)
    student, _ = register(portal, 'advice_student')
    before = student.get('/api/v1/tickets').json['data']['total']
    response = post(student, PATH, {
        'description': '宿舍空调还吹热风，床板也太短，但我现在主要想了解床板怎么加长。',
    })
    assert response.status_code == 200
    assert response.json['data']['advice_topic'] == 'bed_extension'
    assert set(response.json['data']) == {'draft', 'category', 'hints', 'advice_topic'}
    assert student.get('/api/v1/tickets').json['data']['total'] == before


@pytest.mark.parametrize('topic', [None, 'floor_tile_damage', 'smoke_electrical', {'body': 'untrusted text'}, 'unknown'])
def test_SA02_wrong_advice_topic_preserves_draft_and_local_choice(portal, monkeypatch, topic):
    monkeypatch.setattr(course_gateway, 'chat', lambda *_: model_reply(topic))
    student, _ = register(portal, 'advice_student')
    response = post(student, PATH, {'description': '空调运行十几分钟后仍旧吹热风。'})
    assert response.status_code == 200
    assert response.json['data']['advice_topic'] == 'ac_not_cooling'
    assert 'untrusted text' not in response.text


def test_SA02_SA03_topic_cannot_promote_risk_or_override_priority(portal, monkeypatch):
    monkeypatch.setattr(course_gateway, 'chat', lambda *_: model_reply('ac_not_cooling'))
    student, _ = register(portal, 'advice_student')
    danger = post(student, PATH, {'description': '空调吹热风，而且插座冒烟还有焦味。'})
    assert danger.json['data']['advice_topic'] == 'smoke_electrical'
    unrelated = post(student, PATH, {'description': '宿舍电脑连得上校园网但是打不开网页。'})
    assert unrelated.json['data']['advice_topic'] is None
