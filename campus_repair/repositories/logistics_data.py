"""SQLite queries shared by the workspace and the read-only tool endpoint."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3

from campus_repair.repositories import store


@contextmanager
def read_only(path):
    uri = Path(path).absolute().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True, timeout=2)) as db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA query_only=ON')
        yield db


def active_notices(*, start, end, building='', category='', demo=False, identifier=None, db=None):
    sql = """SELECT * FROM logistics_notices
             WHERE published=1 AND demo<=? AND starts<? AND ends>?
               AND (?='' OR building IN ('*',?)) AND (?='' OR category=?)
               AND (? IS NULL OR id=?)
             ORDER BY starts DESC,id DESC LIMIT 50"""
    values = (int(demo), end, start, building, building, category, category, identifier, identifier)
    if db is None:
        return store.many(sql, values)
    return [dict(row) for row in db.execute(sql, values)]


def public_guides(demo, identifier=None):
    return store.many("""SELECT e.guide_id AS id,e.version,e.title,e.category,e.body,e.source,e.source_url,g.demo
                         FROM logistics_guides g JOIN logistics_guide_editions e
                           ON e.guide_id=g.id AND e.version=g.published_version
                         WHERE g.demo<=? AND (? IS NULL OR e.guide_id=?)
                         ORDER BY e.guide_id DESC LIMIT 100""", (int(demo), identifier, identifier))


def public_passages(demo):
    return store.many("""SELECT p.*,e.title,e.source,e.source_url,g.demo
                         FROM logistics_passages p JOIN logistics_guides g
                           ON p.guide_id=g.id AND p.version=g.published_version
                         JOIN logistics_guide_editions e ON e.guide_id=p.guide_id AND e.version=p.version
                         WHERE g.demo<=? ORDER BY p.guide_id DESC,p.position LIMIT 1200""", (int(demo),))
