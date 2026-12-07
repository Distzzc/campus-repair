"""Evidence-linked summary for an assigned repair worker."""
import json
import re
import unicodedata

from campus_repair import course_gateway
from campus_repair.repositories import store
from campus_repair.services.accounts import BusinessError, fail
from campus_repair.services.fault_signals import fault_signals
from campus_repair.services.workorders import authorized

PROMPT_VERSION = 'worker-timeline-v1'
EXCERPT_LIMIT = 180
RECORD_LIMIT = 8
HIGHLIGHT_LIMIT = 3
STATUS_LABELS = {
    'waiting': '等待管理员分配。',
    'assigned': '待维修人员接单。',
    'working': '正在处理，记录检查情况后可提交维修结果。',
    'confirm': '维修结果已提交，等待学生确认。',
    'completed': '学生已确认完成。',
    'cancelled': '工单已取消。',
}
STATUS_ACTIONS = {'assigned': 'assign', 'confirm': 'finish', 'completed': 'confirm', 'cancelled': 'cancel'}
WORK_TERMS = (
    '排查', '现场检查', '检查', '检测', '测量', '复测', '测试', '故障复现', '无法复现',
    '重新接线', '重新配置', '重启', '复位', '更换', '紧固', '清理', '清除堵塞', '疏通',
    '恢复正常', '已恢复', '未恢复', '仍未恢复', '仍异常', '未解决', '故障排除',
    '无异常', '无明显异常', '已修复', '未修复', '无法修复', '待复查', '需复查', '待观察',
    '等待配件', '缺少配件', '已停用', '已隔离',
)
WORK_PATTERN = re.compile('|'.join(re.escape(term) for term in sorted(WORK_TERMS, key=len, reverse=True)))
SYSTEM_PROMPT = '''你在为维修人员整理本轮处理时间线。输入是已授权记录的白名单故障词、处理词及操作类型。
从编号较小的较早记录到编号较大的较新记录，选出最多三条最能说明故障检查、实际处理、复测结论或仍存在的问题的记录。
优先选最终结果及有具体对象的检查、处理或复测。同类重复操作优先保留较新的记录。
纯联系、等待和只有笼统状态的记录，在有更具体证据时跳过。仅有明确待复查或等待配件等障碍时可选该记录。
只返回 JSON 对象，例如 {"highlights":[1,3]}。只使用输入中的临时编号，每条最多一次。已有实质处理线索时至少选一条。不要返回正文、改写或额外字段。'''


def excerpt(value):
    value = value.strip()
    return value if len(value) <= EXCERPT_LIMIT else value[:EXCERPT_LIMIT].rstrip() + '…'


def event_excerpt(event):
    if event is None:
        return None
    return {'event_id': event['id'], 'kind': event['action'], 'text': excerpt(event['note']),
            'created_at': event['created_at']}


def latest_event(ticket_id, action):
    return store.one(
        'SELECT id, action, note, created_at FROM events WHERE ticket_id=? AND action=? ORDER BY id DESC LIMIT 1',
        (ticket_id, action),
    )


def current_progress(ticket, reopen):
    status = ticket['status']
    if status == 'working' and reopen:
        return {'label': '学生反馈问题未解决，请继续处理。', 'source': event_excerpt(reopen)}
    action = STATUS_ACTIONS.get(status)
    source = latest_event(ticket['id'], action) if action else None
    return {'label': STATUS_LABELS[status], 'source': event_excerpt(source)}


def recent_records(ticket_id, worker_id, reopened_after):
    rows = store.many(
        """SELECT id, action, note, created_at FROM events
           WHERE ticket_id=? AND actor_id=? AND id>? AND action IN ('note', 'finish')
             AND length(trim(note)) > 0 ORDER BY id DESC LIMIT ?""",
        (ticket_id, worker_id, reopened_after, RECORD_LIMIT),
    )
    return rows[::-1]


def work_terms(note):
    source = unicodedata.normalize('NFKC', note)
    terms = list(dict.fromkeys(match[0] for match in WORK_PATTERN.finditer(source)))[:8]
    return {'work': terms, 'faults': fault_signals({'title': '', 'description': note})}


def model_context(category, description, records):
    available = {}
    evidence = []
    latest = {(row['action'], row['note'].strip()): index for index, row in enumerate(records, 1)}
    for index, row in enumerate(records, 1):
        if latest[row['action'], row['note'].strip()] != index:
            continue
        terms = work_terms(row['note'])
        if terms['work'] or terms['faults']:
            available[index] = row
            evidence.append({'ref': index, 'action': row['action'], **terms})
    report_terms = fault_signals({'title': '', 'description': description})
    return {'category': category, 'reported_faults': report_terms, 'records': evidence}, available


def parse_highlights(envelope, available):
    result = json.loads(envelope['choices'][0]['message']['content'])
    if not isinstance(result, dict) or result.keys() != {'highlights'}:
        raise ValueError()
    picks = result['highlights']
    if not isinstance(picks, list) or not 1 <= len(picks) <= HIGHLIGHT_LIMIT:
        raise ValueError()
    if any(type(pick) is not int or pick not in available for pick in picks):
        raise ValueError()
    if len(set(picks)) != len(picks):
        raise ValueError()
    return [event_excerpt(available[index]) for index in sorted(picks)]


def choose_highlights(config, worker_id, limiter, category, description, records):
    context, available = model_context(category, description, records)
    if not available:
        return None, '可供 AI 整理的线索不足，已按时间显示近期处理记录。'
    if not config['AI_API_KEY']:
        return None, 'AI 暂不可用，已按时间显示近期处理记录。'
    try:
        limiter.consume(worker_id)
    except BusinessError as error:
        if error.code != 'AI_RATE_LIMITED':
            raise
        return None, 'AI 请求较多，已按时间显示近期处理记录。'
    payload = {'model': config['AI_MODEL'], 'temperature': 0, 'max_tokens': 512,
               'messages': [{'role': 'system', 'content': SYSTEM_PROMPT},
                            {'role': 'user', 'content': json.dumps(context, ensure_ascii=False)}]}
    try:
        output = course_gateway.chat(payload, config['AI_API_KEY'], config['AI_TIMEOUT_SECONDS'])
        return parse_highlights(output, available), None
    except (course_gateway.GatewayError, KeyError, IndexError, TypeError, ValueError, RecursionError):
        return None, 'AI 暂不可用，已按时间显示近期处理记录。'


def summarize(user, ticket_id, data, config, limiter):
    if user['role'] != 'worker':
        fail(403, 'FORBIDDEN', '仅获派的维修人员可以查看处理摘要')
    if data:
        fail(400, 'VALIDATION_ERROR', '时间线摘要请求不接受额外参数')
    ticket = authorized(user, ticket_id)
    reopened = latest_event(ticket_id, 'reopen')
    records = recent_records(ticket_id, user['id'], reopened['id'] if reopened else 0)
    progress = current_progress(ticket, reopened)
    highlights, notice = [], None
    mode = 'empty'
    if records:
        highlights, notice = choose_highlights(config, user['id'], limiter, ticket['category'],
                                               ticket['description'], records)
        mode = 'ai'
        if highlights is None:
            mode = 'local'
            highlights = [event_excerpt(record) for record in records[-HIGHLIGHT_LIMIT:]]
    if authorized(user, ticket_id)['version'] != ticket['version']:
        fail(409, 'STATE_CONFLICT', '工单已更新，请刷新详情后重新查看摘要')
    return {'mode': mode, 'report': excerpt(ticket['description']), 'highlights': highlights,
            'progress': progress, 'notice': notice, 'version': ticket['version']}
