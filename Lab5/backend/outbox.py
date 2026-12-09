import json
import uuid

from storage import rows, transaction


def initialize(db):
    db.execute(
        "CREATE TABLE IF NOT EXISTS outbox ("
        "id TEXT PRIMARY KEY, destination TEXT NOT NULL, "
        "body TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0)"
    )


def enqueue(db, destination, body):
    db.execute('INSERT INTO outbox(id,destination,body) VALUES(?,?,?)',
               (str(uuid.uuid4()), destination, json.dumps(body)))


def pending():
    return rows('SELECT * FROM outbox WHERE sent=0 LIMIT 100')


def mark_sent(message_id):
    with transaction() as db:
        db.execute('UPDATE outbox SET sent=1 WHERE id=?', (message_id,))
