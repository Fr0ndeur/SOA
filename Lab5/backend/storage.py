import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

DB = os.getenv('DB_PATH', '/data/service.db')


def prepare_database():
    Path(DB).parent.mkdir(parents=True, exist_ok=True)


@contextmanager
def transaction():
    db = sqlite3.connect(DB, timeout=15)
    db.row_factory = sqlite3.Row
    try:
        db.execute('PRAGMA busy_timeout=15000')
        db.execute('BEGIN IMMEDIATE')
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def rows(sql, params=()):
    with transaction() as db:
        return [dict(r) for r in db.execute(sql, params).fetchall()]
