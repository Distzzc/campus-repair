"""Initial public service guides and clearly marked classroom examples."""
from datetime import datetime, time as clock, timedelta

from campus_repair import course_gateway
from campus_repair.repositories import store
from campus_repair.services import logistics

IT = 'https://its.pku.edu.cn/about_8.jsp'
CARDS = 'https://its.pku.edu.cn/cardservice.jsp'
CARD_OFFICE = 'https://netportal.pku.edu.cn/announce/tz20250508115541.jsp'
DINING = 'https://cyzx.pku.edu.cn/fwzn/345f210ada4b46f18ca00c381f271650.htm'
DINING_CARD = 'https://cyzx.pku.edu.cn/fwzn/48957a7915394927ba2a163aa5119222.htm'
GENERAL = 'https://zwb.pku.edu.cn/'
REPORT = 'https://zwb.pku.edu.cn/zwdt/xwdt/50120zwb313670.htm'

GUIDES = (
    ('补办或咨询校园卡', 'cards', '北京大学计算中心 · 校园卡中心搬迁通知', CARD_OFFICE,
     '校园卡管理与结算中心在燕园理科一号楼一层1156室。需要现场咨询校园卡补办等业务时，可先查看计算中心的校园卡服务说明，再在本服务台地图查找「校园卡管理与结算中心」。'),
    ('校园卡充值与餐卡窗口', 'cards', '北京大学餐饮中心 · 校园卡服务', DINING_CARD,
     '校园卡可通过学校公布的线上入口充值。可在理科一号楼计算中心大厅附近或学生公寓28号楼后勤服务大厅查找自助充值点。办理临时餐卡等业务，请先核对餐饮中心的服务范围。'),
    ('电子校园卡', 'cards', '北京大学计算中心 · 校园卡服务', CARDS,
     '北京大学 App 中的「校园卡」可开启电子校园卡。设置前请核对手机型号和系统是否适用，具体开通流程以计算中心发布的说明为准。'),
    ('校园网连不上时先检查什么', 'network', '北京大学计算中心 · 校园网络服务', IT,
     '先确认连接的是自己有权限使用的校园网，并核对是否需要通过校园网认证。若同一地点多台设备同时异常，记录地点、时间和报错现象，查询有效停网公告，再通过官方校园网络服务渠道咨询。请勿在报修里填写密码。'),
    ('校外访问校内网络资源', 'network', '北京大学计算中心 · 校园网络服务', IT,
     '需要在校外使用学校授权的网络资源时，可从计算中心的校园网络服务页面查询对应的远程访问方式，按资源范围选择学校提供的认证入口。'),
    ('提交宿舍和公共设施报修', 'housing', '北京大学总务部 · 校园环境与后勤报修平台', REPORT,
     '提交设施维修时，建议写清所在楼栋、具体位置、出现问题的时间、现象和影响。北京大学信息门户也提供后勤报修渠道。请只在对应受控表单填写维修所需的地址。'),
    ('宿舍停水时如何核对公告', 'housing', '课程演示指南 · 校园后勤服务台', '',
     '先核对是单个水龙头异常还是所在楼层或楼栋也受影响，打开后勤公告并按楼栋筛选。公告的适用时段和恢复说明以发布文字为准。暂未查到公告、问题仍然持续时，可向后勤反映或提交报修。'),
    ('宿舍停电时如何描述故障', 'housing', '课程演示指南 · 校园后勤服务台', '',
     '在安全情况下记录是房间、走廊还是整层受影响，并查找停电公告。如有异味、冒烟或火花，远离相关设备并立即联系校方现场人员。反馈时说明出现时间和影响范围。'),
    ('公共区域施工与地面破损', 'housing', '课程演示指南 · 校园后勤服务台', '',
     '遇到施工或地砖破损时，请留意现场的围挡及提示，从可安全通行的位置绕行。报告地点时可写明附近楼栋或易辨认的标志，方便现场人员定位。'),
    ('燕园食堂位置与咨询', 'food', '北京大学餐饮中心 · 食堂服务', DINING,
     '燕园校内可在食堂目录中查看农园、学一、学五、家园和燕南等地点。地图可以查询大致方位。各楼层开餐和节假日调整请以餐饮中心近期通知为准。'),
    ('后勤服务大厅与总务部', 'service', '北京大学总务部及计算中心公开资料', GENERAL,
     '后勤服务大厅设在学生公寓28号楼地下一层。北大科技大厦9层为总务部公布的办公地址。查询具体窗口时请先确认办理事项，地图可分别显示两处。'),
    ('后勤值班和服务渠道', 'service', '北京大学总务部 · 服务电话', GENERAL,
     '总务部网站公开列有燕园后勤服务和公寓服务的渠道，以及节假日值班等安排。遇到现场异常，可从总务部页面寻找当前适用的值班或服务方式。'),
)


def seed(demo):
    with store.transaction():
        for index, (title, category, source, url, body) in enumerate(GUIDES, 1):
            example = not bool(url)
            if example and not demo:
                continue
            marker = f'guide-{index:02}'
            if not store.execute('INSERT OR IGNORE INTO logistics_seed_markers VALUES (?)', (marker,)).rowcount:
                continue
            identifier = store.execute('''INSERT INTO logistics_guides
                (title,category,body,source,source_url,published_version,demo)
                VALUES (?,?,?,?,?,1,?)''', (title, category, body, source, url, int(example))).lastrowid
            row = {'id': identifier, 'title': title, 'category': category, 'body': body,
                   'source': source, 'source_url': url}
            passages = list(logistics.guide_passages(body))
            logistics.add_edition(row, 1, passages, [None] * len(passages))
        if demo and store.execute("INSERT OR IGNORE INTO logistics_seed_markers VALUES ('notice-a3')").rowcount:
            today = datetime.now(logistics.BEIJING).date()
            midnight = datetime.combine(today, clock(), logistics.BEIJING)
            store.execute('''INSERT INTO logistics_notices
                (title,category,building,body,source,source_url,starts,ends,published,demo)
                VALUES (?,?,?,?,?,?,?, ?,1,1)''', (
                '演示楼 A3 供水检修（演示）', 'water', 'demo-a3',
                '这是虚构的课程演示公告。用于展示供水公告的时间和楼栋匹配。',
                '课程演示数据', '', int(midnight.timestamp()), int((midnight + timedelta(days=14)).timestamp())))


def index_initial_guides(config):
    rows = [item for item in store.many('''SELECT p.*,e.title FROM logistics_passages p
        JOIN logistics_guide_editions e ON e.guide_id=p.guide_id AND e.version=p.version
        JOIN logistics_guides g ON g.id=p.guide_id AND g.published_version=p.version
        WHERE p.version=1 AND p.vector IS NULL AND g.demo<=? ORDER BY p.guide_id,p.position''',
        (int(config['DEMO_MODE']),))]
    if not rows:
        return 0
    if not config['AI_API_KEY']:
        raise course_gateway.GatewayError()
    vectors = course_gateway.embeddings([item['title'] + '\n' + item['excerpt'] for item in rows],
                                        config['AI_API_KEY'], config['AI_TIMEOUT_SECONDS'])
    encoded = [logistics.pack_vector(vector) for vector in vectors]
    if any(vector is None for vector in encoded):
        raise course_gateway.GatewayError()
    with store.transaction():
        for row, vector in zip(rows, encoded, strict=True):
            store.execute('''UPDATE logistics_passages SET vector=? WHERE guide_id=? AND version=1 AND position=?
                AND vector IS NULL AND EXISTS (SELECT 1 FROM logistics_guides g
                WHERE g.id=logistics_passages.guide_id AND g.published_version=1)''',
                (vector, row['guide_id'], row['position']))
    return len(rows)
