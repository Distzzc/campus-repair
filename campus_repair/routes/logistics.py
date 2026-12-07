"""Authenticated campus logistics pages and management APIs."""
from time import time

from flask import Blueprint, current_app, g, redirect, render_template, request

from campus_repair.repositories import logistics_data
from campus_repair.routes.portal import authenticated, body, current_session, success
from campus_repair.services import accounts, logistics, logistics_assistant
from campus_repair.services.logistics_catalog import (
    CATALOG, NOTICE_GROUPS, PLACE_GROUPS, available_buildings,
)

blueprint = Blueprint('logistics', __name__, url_prefix='/logistics')
api = Blueprint('logistics_api', __name__, url_prefix='/api/v1/logistics')
TITLES = {'home': '校园后勤服务台', 'map': '燕园后勤地图', 'notices': '后勤公告',
          'notice': '公告详情', 'guides': '办事指南', 'guide': '指南详情',
          'ask': '问后勤', 'admin': '后勤内容管理'}


def workspace(user, section, **values):
    return render_template('workspace.html', user=user, page=request.path, ticket_id=None,
                           logistics_section=section, logistics_title=TITLES[section], **values)


def checked_identifier(identifier):
    if identifier is not None and not 1 <= identifier <= 2**63 - 1:
        accounts.fail(404, 'NOT_FOUND', '资料暂不可用')
    return identifier


def student_home(user):
    demo = current_app.config['DEMO_MODE']
    return workspace(user, 'home', notices=logistics.notices(demo=demo)[:3],
                     guides=logistics_data.public_guides(demo)[:5])


@blueprint.get('/<any(map,notices,guides,ask,admin):section>')
def view(section):
    user = accounts.user_for(current_session())
    if not user:
        return redirect('/login')
    if section == 'admin':
        logistics.role(user, 'admin')
        return workspace(user, section, guides=logistics.admin_guides(user), notices=logistics.admin_notices(user),
                         buildings=available_buildings(current_app.config['DEMO_MODE']),
                         notice_groups=NOTICE_GROUPS, guide_groups=logistics.GUIDE_CATEGORIES,
                         demo=current_app.config['DEMO_MODE'], mcp=logistics_assistant.admin_tools(user, current_app.config))
    logistics.role(user, 'student')
    demo = current_app.config['DEMO_MODE']
    if section == 'map':
        return workspace(user, section, places=CATALOG, place_groups=PLACE_GROUPS)
    if section == 'notices':
        building, category = request.args.get('building', ''), request.args.get('category', '')
        buildings = available_buildings(demo)
        if building:
            logistics.selection(building, buildings)
        if category:
            logistics.selection(category, NOTICE_GROUPS)
        return workspace(user, section, notices=logistics.notices(demo=demo, building=building, category=category),
                         buildings=buildings, notice_groups=NOTICE_GROUPS, building=building, category=category)
    if section == 'guides':
        return workspace(user, section, guides=logistics_data.public_guides(demo),
                         guide_groups=logistics.GUIDE_CATEGORIES)
    return workspace(user, section, demo=demo)


@blueprint.get('/<any(notices,guides):section>/<int:identifier>')
def detail(section, identifier):
    user = accounts.user_for(current_session())
    if not user:
        return redirect('/login')
    logistics.role(user, 'student')
    checked_identifier(identifier)
    demo = current_app.config['DEMO_MODE']
    if section == 'notices':
        # Consultations about future dates can link to a published notice that
        # begins later. Withdrawn and expired notices are unavailable.
        now = int(time())
        items = logistics.notices(demo=demo, identifier=identifier, start=now, end=4133980800)
        if not items:
            accounts.fail(404, 'NOT_FOUND', '公告已撤下或不可用')
        return workspace(user, 'notice', notice=items[0])
    items = logistics_data.public_guides(demo, identifier)
    if not items:
        accounts.fail(404, 'NOT_FOUND', '指南已撤下或不可用')
    return workspace(user, 'guide', guide=items[0], passages=list(logistics.guide_passages(items[0]['body'])))


@api.post('/notices')
@api.post('/notices/<int:identifier>')
@authenticated
def notice_write(identifier=None):
    request.max_content_length = 32 * 1024
    return success(logistics.save_notice(g.user, body(), current_app.config, checked_identifier(identifier)))


@api.post('/notices/<int:identifier>/<any(publish,withdraw):operation>')
@authenticated
def notice_publication(identifier, operation):
    request.max_content_length = 2048
    return success(logistics.publish_notice(g.user, checked_identifier(identifier), body(), operation == 'publish'))


@api.post('/guides')
@api.post('/guides/<int:identifier>')
@authenticated
def guide_write(identifier=None):
    request.max_content_length = 160 * 1024
    return success(logistics.save_guide(g.user, body(), current_app.config, checked_identifier(identifier)))


@api.post('/guides/extract')
@authenticated
def guide_extract():
    logistics.role(g.user, 'admin')
    request.max_content_length = logistics.MAX_GUIDE_BYTES + 8192
    file = request.files.get('file')
    if not file:
        accounts.fail(400, 'VALIDATION_ERROR', '请选择指南文件')
    return success({'body': logistics.upload_text(file.filename, file.read(logistics.MAX_GUIDE_BYTES + 1))})


@api.post('/guides/<int:identifier>/<any(publish,withdraw):operation>')
@authenticated
def guide_publication(identifier, operation):
    request.max_content_length = 2048
    return success(logistics.publish_guide(g.user, checked_identifier(identifier), body(), current_app.config,
                                          operation == 'publish'))


@api.post('/tools/<any(connect,disconnect):operation>')
@authenticated
def tools(operation):
    return success(logistics_assistant.connect(g.user, current_app.config, operation == 'connect'))


@api.get('/tools')
@authenticated
def tool_log():
    return success(logistics_assistant.admin_tools(g.user, current_app.config))


@api.post('/ask')
@authenticated
def ask():
    request.max_content_length = 8192
    result = logistics_assistant.reply(g.user, current_session(), body(), current_app.config,
                                       current_app.extensions['ai_suggestion_limit'])
    response = success(result)
    response.headers['Cache-Control'] = 'no-store'
    return response


@api.get('/prefill/<identifier>')
@authenticated
def repair_prefill(identifier):
    response = success(logistics_assistant.prefill(g.user, current_session(), identifier))
    response.headers['Cache-Control'] = 'no-store'
    return response
