"""Read-only MCP tool contracts shared by the tool service and its host."""
from campus_repair.services import logistics
from campus_repair.services.logistics_catalog import available_buildings, find_places, NOTICE_GROUPS

PROTOCOL = '2025-11-25'
TOOLS = [
    {'name': 'list_active_notices', 'description': '查燕园指定楼栋及时段有效的后勤公告。',
     'inputSchema': {'type': 'object', 'additionalProperties': False,
                     'required': ['building', 'start', 'end', 'category'],
                     'properties': {'building': {'type': 'string', 'maxLength': 16},
                                    'start': {'type': 'integer'}, 'end': {'type': 'integer'},
                                    'category': {'type': 'string', 'enum': ['', *NOTICE_GROUPS]}}}},
    {'name': 'find_campus_place', 'description': '按名称或服务类别查燕园的服务地点及地图标识。',
     'inputSchema': {'type': 'object', 'additionalProperties': False, 'required': ['query'],
                     'properties': {'query': {'type': 'string', 'minLength': 2, 'maxLength': 80}}}},
]
TOOL_NAMES = {item['name'] for item in TOOLS}


def validate(name, args, demo):
    if not isinstance(args, dict):
        return False
    if name == 'find_campus_place':
        query = args.get('query')
        return set(args) == {'query'} and isinstance(query, str) and 2 <= len(query.strip()) <= 80
    if name != 'list_active_notices' or set(args) != {'building', 'start', 'end', 'category'}:
        return False
    building, category = args['building'], args['category']
    start, end = args['start'], args['end']
    return (isinstance(building, str) and building in available_buildings(demo)
            and isinstance(category, str) and category in ('', *NOTICE_GROUPS)
            and type(start) is int and type(end) is int and 1577836800 <= start < end <= 4133980800
            and end - start <= 86400)


def execute(name, args, demo, db):
    if not validate(name, args, demo):
        raise ValueError()
    if name == 'find_campus_place':
        return [{'id': item['id'], 'name': item['name'], 'location': item['location']}
                for item in find_places(args['query'])[:5]]
    return [{'id': item['id'], 'title': item['title'], 'version': item['version']}
            for item in logistics.notices(**args, demo=demo, db=db)[:5]]
