"""Explicit versioned migrations, separate from health-only initialization."""
from contextlib import closing
from pathlib import Path
from campus_repair.db import open_connection

MIGRATIONS = ('001_workflow.sql', '002_logistics.sql')


def migrate(config):
    with closing(open_connection(config)) as db:
        version = db.execute('PRAGMA user_version').fetchone()[0]
        for filename in MIGRATIONS[version:]:
            sql = (Path(__file__).parent / 'migrations' / filename).read_text(encoding='utf-8')
            try:
                db.executescript(sql)
            except Exception:
                db.rollback()
                raise
