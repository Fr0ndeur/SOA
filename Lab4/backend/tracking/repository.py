import outbox
from storage import prepare_database, rows, transaction


def initialize():
    prepare_database()
    with transaction() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS sessions ("
            "id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, "
            "duration_seconds INTEGER NOT NULL, status TEXT NOT NULL)"
        )
        outbox.initialize(db)


def create(event):
    with transaction() as db:
        db.execute(
            'INSERT INTO sessions VALUES(?,?,?,?)',
            (event['id'], event['user_id'], event['duration_seconds'], 'pending'),
        )
        outbox.enqueue(db, 'sessions', event)


def finish(event, failed):
    with transaction() as db:
        # This conditional update is the idempotent compensation.
        db.execute('UPDATE sessions SET status=? WHERE id=? AND status=?',
                   ('compensated' if failed else 'completed', event['id'], 'pending'))


def find(session_id):
    sessions = rows('SELECT * FROM sessions WHERE id=?', (session_id,))
    return sessions[0] if sessions else None


def debug_state():
    return dict(
        sessions=rows('SELECT * FROM sessions'),
        outbox=rows('SELECT * FROM outbox'),
    )
