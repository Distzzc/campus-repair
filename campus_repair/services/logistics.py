"""Authorization, publication and retrieval for campus logistics information."""
from datetime import datetime
import math
import re
import struct
from time import time
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from campus_repair import course_gateway
from campus_repair.repositories import logistics_data, store
from campus_repair.services.accounts import fail, text
from campus_repair.services.logistics_catalog import (
    BUILDINGS, NOTICE_GROUPS, available_buildings, clean_term,
)

BEIJING = ZoneInfo('Asia/Shanghai')
GUIDE_CATEGORIES = {'cards': '校园卡', 'network': '校园网络', 'housing': '宿舍与报修',
                    'food': '餐饮', 'service': '后勤办事'}
MAX_GUIDE_BYTES = 64 * 1024
VECTOR = struct.Struct('<2048f')
COMMON_TERMS = {'什么', '怎么', '如何', '怎样', '可以', '问题', '怎么办', '请问', '哪里'}


def role(user, expected):
    if user['role'] != expected:
        fail(403, 'FORBIDDEN', '当前账户无权使用此功能')


def epoch(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d', value):
        fail(400, 'VALIDATION_ERROR', '请选择北京时间')
    try:
        value = datetime.fromisoformat(value)
        if not 2020 <= value.year <= 2100:
            raise ValueError()
        return int(value.replace(tzinfo=BEIJING).timestamp())
    except ValueError:
        fail(400, 'VALIDATION_ERROR', '日期或时间无效')


def local_time(value):
    return datetime.fromtimestamp(value, BEIJING).strftime('%Y-%m-%dT%H:%M')


def selection(value, choices):
    if not isinstance(value, str) or value not in choices:
        fail(400, 'VALIDATION_ERROR', '请选择有效的分类或楼栋')
    return value


def source_fields(data):
    title = text(data.get('title'), '标题', 2, 100)
    source = text(data.get('source'), '资料出处', 2, 120)
    raw = data.get('source_url') or ''
    if not isinstance(raw, str) or len(raw) > 600 or re.search(r'[\s\\\x00-\x1f]', raw):
        fail(400, 'VALIDATION_ERROR', '来源链接需为有效 HTTPS 地址')
    if raw:
        try:
            url = urlsplit(raw)
            if url.scheme != 'https' or not url.hostname or url.username or url.password:
                raise ValueError()
            if url.port is not None and url.port != 443:
                raise ValueError()
        except ValueError:
            fail(400, 'VALIDATION_ERROR', '来源链接需为有效 HTTPS 地址')
    return title, source, raw


def classroom_demo(value, config):
    if type(value) is not bool or (value and not config['DEMO_MODE']):
        fail(400, 'VALIDATION_ERROR', '当前环境不允许此演示标记')
    return int(value)


def format_notice(item):
    return {**item, 'building_name': BUILDINGS[item['building']],
            'category_name': NOTICE_GROUPS[item['category']],
            'starts_local': local_time(item['starts']), 'ends_local': local_time(item['ends'])}


def notices(*, demo, start=None, end=None, building='', category='', identifier=None, db=None):
    start = int(time()) if start is None else start
    end = start + 1 if end is None else end
    rows = logistics_data.active_notices(start=start, end=end, building=building, category=category,
                                        demo=demo, identifier=identifier, db=db)
    return [format_notice(item) for item in rows]


def revision(data):
    value = data.get('version')
    if type(value) is not int or value < 1 or value > 2**31:
        fail(400, 'VALIDATION_ERROR', '版本无效，请刷新后重试')
    return value


def require_change(cursor):
    if cursor.rowcount != 1:
        fail(409, 'STATE_CONFLICT', '内容已被修改，请刷新后重试')


def admin_notices(user):
    role(user, 'admin')
    return [format_notice(item) for item in store.many('SELECT * FROM logistics_notices ORDER BY id DESC LIMIT 100')]


def save_notice(user, data, config, identifier=None):
    role(user, 'admin')
    title, source, source_url = source_fields(data)
    category = selection(data.get('category'), NOTICE_GROUPS)
    building = selection(data.get('building'), available_buildings(config['DEMO_MODE']))
    starts, ends = epoch(data.get('starts')), epoch(data.get('ends'))
    if ends <= starts or ends - starts > 90 * 86400:
        fail(400, 'VALIDATION_ERROR', '结束时间须晚于开始时间，且公告时段最多 90 天')
    body = text(data.get('body'), '公告正文', 5, 4000)
    demo = classroom_demo(data.get('demo', False), config)
    if building == 'demo-a3' and not demo:
        fail(400, 'VALIDATION_ERROR', '演示楼栋只能用于演示公告')
    values = (title, category, building, body, source, source_url, starts, ends, demo)
    with store.transaction():
        if identifier is None:
            identifier = store.execute("""INSERT INTO logistics_notices
                (title,category,building,body,source,source_url,starts,ends,demo)
                VALUES (?,?,?,?,?,?,?,?,?)""", values).lastrowid
        else:
            require_change(store.execute("""UPDATE logistics_notices SET title=?,category=?,building=?,
                body=?,source=?,source_url=?,starts=?,ends=?,demo=?,published=0,version=version+1
                WHERE id=? AND version=?""", (*values, identifier, revision(data))))
        return format_notice(store.one('SELECT * FROM logistics_notices WHERE id=?', (identifier,)))


def publish_notice(user, identifier, data, publish):
    role(user, 'admin')
    with store.transaction():
        require_change(store.execute("""UPDATE logistics_notices SET published=?,version=version+1
            WHERE id=? AND version=?""", (int(publish), identifier, revision(data))))
        return format_notice(store.one('SELECT * FROM logistics_notices WHERE id=?', (identifier,)))


def upload_text(filename, raw):
    if not re.fullmatch(r'[^/\\\x00-\x1f]{1,240}\.(?:md|txt)', filename or '', flags=re.I):
        fail(400, 'VALIDATION_ERROR', '请选择 UTF-8 格式的 TXT 或 Markdown 文档')
    if len(raw) > MAX_GUIDE_BYTES:
        fail(400, 'VALIDATION_ERROR', '指南文件上限为 64 KiB')
    try:
        decoded = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        fail(400, 'VALIDATION_ERROR', '文件无法按 UTF-8 读取')
    return guide_text(decoded)


def guide_text(value):
    if (not isinstance(value, str) or len(value.encode('utf-8', errors='replace')) > MAX_GUIDE_BYTES
            or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]', value)):
        fail(400, 'VALIDATION_ERROR', '指南需为不超过 64 KiB 的有效文本')
    return text(value.replace('\r\n', '\n').replace('\r', '\n'), '指南正文', 8, MAX_GUIDE_BYTES)


def admin_guides(user):
    role(user, 'admin')
    return store.many('SELECT * FROM logistics_guides ORDER BY id DESC LIMIT 100')


def save_guide(user, data, config, identifier=None):
    role(user, 'admin')
    title, source, source_url = source_fields(data)
    category = selection(data.get('category'), GUIDE_CATEGORIES)
    body = guide_text(data.get('body'))
    demo = classroom_demo(data.get('demo', False), config)
    values = (title, category, body, source, source_url, demo)
    with store.transaction():
        if identifier is None:
            identifier = store.execute("""INSERT INTO logistics_guides
                (title,category,body,source,source_url,demo) VALUES (?,?,?,?,?,?)""", values).lastrowid
        else:
            require_change(store.execute("""UPDATE logistics_guides SET
                title=?,category=?,body=?,source=?,source_url=?,demo=?,version=version+1
                WHERE id=? AND version=? AND (published_version IS NULL OR demo=?)""",
                (*values, identifier, revision(data), demo)))
        return store.one('SELECT * FROM logistics_guides WHERE id=?', (identifier,))


def guide_passages(value):
    section = '正文'
    remaining = value
    while remaining:
        end = min(len(remaining), 1400)
        if end < len(remaining):
            line_end = remaining.rfind('\n', 1050, end)
            if line_end > 0:
                end = line_end
        excerpt, remaining = remaining[:end].strip(), remaining[end:].lstrip()
        if excerpt:
            heading = re.search(r'(?m)^#{1,6}\s+([^\n]+)', excerpt)
            if heading:
                section = heading[1].strip()[:100]
            yield section, excerpt


def pack_vector(numbers):
    length = math.sqrt(sum(number * number for number in numbers))
    return VECTOR.pack(*(number / length for number in numbers)) if length else None


def add_edition(row, version, passages, vectors):
    store.execute("""INSERT INTO logistics_guide_editions
        (guide_id,version,title,category,body,source,source_url) VALUES (?,?,?,?,?,?,?)""",
        (row['id'], version, row['title'], row['category'], row['body'], row['source'], row['source_url']))
    for position, ((section, excerpt), vector) in enumerate(zip(passages, vectors, strict=True), 1):
        store.execute("""INSERT INTO logistics_passages (guide_id,version,position,section,excerpt,vector)
            VALUES (?,?,?,?,?,?)""", (row['id'], version, position, section, excerpt, vector))


def publish_guide(user, identifier, data, config, publish):
    role(user, 'admin')
    version = revision(data)
    vecs, passages = [], []
    if publish:
        if data.get('approved') is not True:
            fail(400, 'VALIDATION_ERROR', '请先确认资料可供学生查询及发送给课程网关')
        row = store.one('SELECT * FROM logistics_guides WHERE id=? AND version=?', (identifier, version))
        if not row:
            fail(409, 'STATE_CONFLICT', '内容已被修改，请刷新后重试')
        passages = list(guide_passages(row['body']))
        key = config['AI_API_KEY']
        if not key:
            fail(503, 'INDEX_UNAVAILABLE', '课程向量服务尚未配置，草稿已保留')
        try:
            vecs = [pack_vector(vector) for vector in course_gateway.embeddings(
                [row['title'] + '\n' + excerpt for _, excerpt in passages], key, config['AI_TIMEOUT_SECONDS'])]
            if any(vector is None for vector in vecs):
                raise course_gateway.GatewayError()
        except course_gateway.GatewayError:
            fail(503, 'INDEX_UNAVAILABLE', '向量索引暂不可用，草稿和原发布版本已保留')
    with store.transaction():
        require_change(store.execute("""UPDATE logistics_guides SET published_version=?,version=version+1
            WHERE id=? AND version=?""", (version + 1 if publish else None, identifier, version)))
        if publish:
            add_edition(row, version + 1, passages, vecs)
        return store.one('SELECT * FROM logistics_guides WHERE id=?', (identifier,))


def terms(value):
    words = re.findall(r'[a-z0-9]+|[\u3400-\u9fff]+', clean_term(value))
    result = set()
    for word in words:
        result.add(word)
        if re.fullmatch(r'[\u3400-\u9fff]+', word):
            result.update(word[index:index + 2] for index in range(len(word) - 1))
    return result


def retrieve(question, demo, query_vector=None):
    keywords = terms(question) - COMMON_TERMS
    unit = VECTOR.unpack(pack_vector(query_vector)) if query_vector and any(query_vector) else ()
    ranked = []
    for row in logistics_data.public_passages(demo):
        lex = len(keywords & terms(row['title'] + ' ' + row['excerpt']))
        semantic = sum(a * b for a, b in zip(unit, VECTOR.unpack(row['vector']))) if unit and row['vector'] else 0
        if lex or semantic >= .48:
            score = min(7, lex) / 9 + max(0, semantic)
            ranked.append((score, row['guide_id'], row['position'], row))
    ranked.sort(key=lambda item: item[:3], reverse=True)
    return [{key: value for key, value in row.items() if key != 'vector'}
            for _, _, _, row in ranked[:4]]
