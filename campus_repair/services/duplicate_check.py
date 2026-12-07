"""Administrator-only comparison of nearby open repair reports."""
from datetime import datetime, timedelta
import json
import re
import unicodedata

from campus_repair import course_gateway
from campus_repair.repositories import store
from campus_repair.services.accounts import BusinessError, fail
from campus_repair.services.workorders import authorized

PROMPT_VERSION = 'admin-duplicates-v1'
OPEN_STATUSES = ('waiting', 'assigned', 'working', 'confirm')
MAX_CANDIDATES = 5
SCAN_LIMIT = 300
TIME_WINDOW = timedelta(hours=48)
LOCATION_SEPARATORS = re.compile(r'[\s·・•，,。;；:：、/\\（）()—-]+')
BUILDING = re.compile(
    r'^(.+?(?:(?<![a-z0-9])[a-z]?\d{1,3}|[一二三四五六七八九十]+|[a-z])(?:栋|座)'
    r'|(?:[a-z]?\d{1,3}|[一二三四五六七八九十]+|[a-z])(?:栋|座))'
)
NAMED_BUILDING = re.compile(r'^((?:图书馆|食堂|体育馆|校医院|活动中心)|.+?(?:楼|图书馆|食堂|体育馆|校医院|活动中心))')
SIGNALS = (
    '校园网连不上', '连不上校园网', '校园网连接失败', '校园网断开', '连不上网', '上不了网',
    '校园网掉线', '频繁掉线', '网络中断', '网络不稳定', '网络卡顿', '网速慢', '断网',
    '没有断网', '没有掉线', '并未断网', '未断网', '没断网', '不断网', '网线损坏', '网口松动', '网络端口松动',
    'wi-fi搜不到', 'wifi搜不到', '搜不到wifi', '无线网搜不到', '无线信号消失',
    'wi-fi可连接', 'wi-fi能连', 'wifi能连', '网络正常', '连接正常',
    '网页打不开', '打不开网页', '无法打开网页', '无法上网', '无网络', '无信号',
    '水龙头漏水', '水龙头滴水', '水龙头坏了', '漏水', '滴水', '渗水', '水管破裂',
    '排水堵塞', '排水口堵塞', '排水不畅', '洗手池堵塞', '下水道堵塞', '返水', '污水外溢', '停水',
    '整层停电', '全楼停电', '整栋停电', '停电', '插座没电', '插座无电', '插座松动',
    '插座冒烟', '电线冒烟', '跳闸', '灯闪烁', '灯一直闪', '灯不亮', '灯不闪', '照明故障',
    '灯管闪烁', '灯泡不亮', '走廊灯', '教室灯', '灯能亮', '灯光正常', '插座有电',
    '空调不制冷', '制冷不佳', '不制冷', '制冷正常', '出热风', '吹热风', '出冷风',
    '空调不制热', '不制热', '制热正常', '空调漏水', '空调滴水', '空调异响',
    '空调无法启动', '空调开不了', '遥控器失灵', '风扇不转', '空调面板报错',
    '椅子晃动', '椅子摇晃', '椅背松动', '椅腿断裂', '桌腿松动', '桌子晃动', '桌面开裂',
    '床架松动', '柜门脱落', '门锁坏了', '门锁卡住', '门关不上', '门打不开', '柜门打不开',
    '窗户关不上', '窗户打不开', '玻璃破裂', '投影仪无信号', '电梯停运', '电梯故障',
)
SIGNAL_PATTERN = re.compile('|'.join(re.escape(term) for term in sorted(SIGNALS, key=len, reverse=True)))
REASONS = {'same_symptom': '故障现象相近', 'shared_outage': '多处报修可能涉及同一服务中断'}
SYSTEM_PROMPT = '''你是校园报修的人工核对助手。输入是同楼栋、同故障分类且时间接近的在办工单故障词。
判断每个候选是否值得人工核对。same_site 为真且设备、现象相符时选 same_symptom。
网络分类下，两单都报告校园网连接中断或连不上校园网，应选 shared_outage，即使 same_site 为假。
校园网断开、掉线、校园网连接失败和连不上校园网是同类中断线索。
仅网页打不开且网络正常、仅网速慢、单独网线损坏或肯定与否定不一致时排除。
不同地点的普通漏水、家具损坏、单台空调或单个灯具故障各自独立。依据不足就不推荐。
只输出 JSON 对象 {"matches": [{"candidate": 1, "reason": "same_symptom"}]}。
candidate 只用输入提供的候选编号，每个最多一次。reason 只能是 same_symptom（现象相符）或 shared_outage（可能同一服务中断）。无匹配时 matches 为空数组。'''


def location_key(value):
    return LOCATION_SEPARATORS.sub('', unicodedata.normalize('NFKC', value).casefold())


def building_key(site):
    normalized = site.replace('号楼', '栋').replace('幢', '栋')
    numbered = BUILDING.match(normalized)
    if numbered:
        return numbered[1]
    named = NAMED_BUILDING.match(normalized)
    return named[1] if named else normalized


def fault_signals(ticket):
    source = unicodedata.normalize('NFKC', ticket['title'] + '\n' + ticket['description']).casefold()
    source = re.sub(r'[^\S\n]+', '', source)
    return list(dict.fromkeys(match[0] for match in SIGNAL_PATTERN.finditer(source)))[:12]


def utc_timestamp(value):
    return value.isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def nearby_candidates(ticket, signals):
    site = location_key(ticket['location'])
    building = building_key(site)
    created = datetime.fromisoformat(ticket['created_at'])
    rows = store.many(
        """SELECT id, title, location, description, status, created_at
           FROM tickets WHERE id <> ? AND category = ? AND demo = ?
             AND status IN ('waiting', 'assigned', 'working', 'confirm')
             AND created_at BETWEEN ? AND ?
           ORDER BY ABS(julianday(created_at) - julianday(?)), id DESC LIMIT ?""",
        (ticket['id'], ticket['category'], ticket['demo'], utc_timestamp(created - TIME_WINDOW),
         utc_timestamp(created + TIME_WINDOW), ticket['created_at'], SCAN_LIMIT),
    )
    candidates = []
    for row in rows:
        candidate_site = location_key(row['location'])
        if building_key(candidate_site) == building:
            candidates.append({**row, 'same_site': candidate_site == site, 'signals': fault_signals(row)})
    candidates.sort(key=lambda row: (row['same_site'], len(set(signals).intersection(row['signals']))),
                    reverse=True)
    return candidates[:MAX_CANDIDATES]


def candidate_item(row, reason):
    return {field: row[field] for field in ('id', 'title', 'location', 'status', 'created_at', 'signals')} | {
        'reason': reason,
    }


def model_payload(model, category, signals, candidates):
    comparison = {'category': category, 'target': signals, 'candidates': [
        {'candidate': index, 'signals': row['signals'], 'same_site': row['same_site']}
        for index, row in candidates.items()
    ]}
    return {
        'model': model, 'temperature': 0, 'max_tokens': 512,
        'messages': [{'role': 'system', 'content': SYSTEM_PROMPT},
                     {'role': 'user', 'content': json.dumps(comparison, ensure_ascii=False)}],
    }


def parse_matches(envelope, candidates):
    result = json.loads(envelope['choices'][0]['message']['content'])
    if not isinstance(result, dict) or result.keys() != {'matches'}:
        raise ValueError()
    matches = result['matches']
    if not isinstance(matches, list) or len(matches) > len(candidates):
        raise ValueError()
    items = []
    seen = set()
    for match in matches:
        if not isinstance(match, dict) or match.keys() != {'candidate', 'reason'}:
            raise ValueError()
        index, reason = match['candidate'], match['reason']
        if type(index) is not int or index not in candidates or index in seen or reason not in REASONS:
            raise ValueError()
        items.append(candidate_item(candidates[index], REASONS[reason]))
        seen.add(index)
    return items


def compare(config, user_id, limiter, category, signals, candidates):
    eligible = {index: row for index, row in enumerate(candidates, 1) if row['signals']}
    if not signals or not eligible:
        return None, '现象线索不足，以下为本地待核对候选。'
    if not config['AI_API_KEY']:
        return None, 'AI 暂不可用，以下为本地待核对候选。'
    try:
        limiter.consume(user_id)
    except BusinessError as error:
        if error.code != 'AI_RATE_LIMITED':
            raise
        return None, 'AI 请求较多，以下为本地待核对候选。'
    try:
        payload = model_payload(config['AI_MODEL'], category, signals, eligible)
        envelope = course_gateway.chat(payload, config['AI_API_KEY'], config['AI_TIMEOUT_SECONDS'])
        return parse_matches(envelope, eligible), None
    except (course_gateway.GatewayError, KeyError, IndexError, TypeError, ValueError, RecursionError):
        return None, 'AI 暂不可用，以下为本地待核对候选。'


def check(user, ticket_id, data, config, limiter):
    if user['role'] != 'admin':
        fail(403, 'FORBIDDEN', '仅管理员可以检查疑似重复工单')
    if data:
        fail(400, 'VALIDATION_ERROR', '查重请求不接受额外参数')
    ticket = authorized(user, ticket_id)
    if ticket['status'] not in OPEN_STATUSES:
        return {'mode': 'closed', 'items': [], 'signals': [], 'notice': '已办结工单无需检查。'}

    signals = fault_signals(ticket)
    candidates = nearby_candidates(ticket, signals)
    if not candidates:
        return {'mode': 'empty', 'items': [], 'signals': signals,
                'notice': '没有找到同楼栋、同分类且提交时间相近的在办工单。'}
    items, notice = compare(config, user['id'], limiter, ticket['category'], signals, candidates)
    if items is not None:
        return {'mode': 'ai', 'items': items, 'signals': signals,
                'notice': None if items else '目前没有足够线索提示疑似重复。'}
    return {'mode': 'local', 'items': [candidate_item(row, '同楼栋同类，提交时间相近') for row in candidates],
            'signals': signals, 'notice': notice}
