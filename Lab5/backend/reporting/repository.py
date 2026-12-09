import sqlite3

import outbox
from storage import prepare_database, rows, transaction


def initialize():
    prepare_database()
    with transaction() as db:
        db.execute('CREATE TABLE IF NOT EXISTS inbox (id TEXT PRIMARY KEY)')
        db.execute(
            "CREATE TABLE IF NOT EXISTS projection ("
            "id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, "
            "duration_seconds INTEGER NOT NULL, created_at REAL NOT NULL)"
        )
        outbox.initialize(db)


def project(event, *, emit_result=True):
    """Inbox + projection + response outbox share one local transaction."""
    with transaction() as db:
        if db.execute('SELECT 1 FROM inbox WHERE id=?', (event['id'],)).fetchone():
            return 'duplicate'
        # Fail before inserting the projection, just as a database write failure.
        try:
            db.execute('SAVEPOINT projection_write')
            if event.get('fail'):
                raise sqlite3.IntegrityError('injected reporting write failure')
            db.execute('INSERT INTO projection VALUES(?,?,?,?)',
                       (event['id'], event['user_id'], event['duration_seconds'],
                        event['created_at']))
            db.execute('RELEASE projection_write')
            destination = 'results'
        except sqlite3.IntegrityError:
            db.execute('ROLLBACK TO projection_write')
            db.execute('RELEASE projection_write')
            destination = 'session.dlq'
        db.execute('INSERT INTO inbox VALUES(?)', (event['id'],))
        if emit_result:
            outbox.enqueue(db, destination, dict(event, result=destination))
    return destination


def total_seconds(user_id):
    result = rows(
        'SELECT coalesce(sum(duration_seconds),0) AS total_seconds FROM projection WHERE user_id=?',
        (user_id,),
    )
    return result[0]['total_seconds']


def debug_state():
    return dict(
        projection=rows('SELECT * FROM projection'),
        inbox=rows('SELECT * FROM inbox'),
        outbox=rows('SELECT * FROM outbox'),
    )
