from storage import prepare_database, rows, transaction


def initialize():
    prepare_database()
    with transaction() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS users ("
            "id INTEGER PRIMARY KEY, email TEXT UNIQUE, daily_limit INTEGER)"
        )
        db.executemany('INSERT OR IGNORE INTO users VALUES(?,?,?)', [
            (5, 'student5@example.com', 28800),
            (6, 'student6@example.com', 28800),
        ])


def find_by_email(email):
    return rows('SELECT * FROM users WHERE email=?', (email,))


def find_by_id(user_id):
    users = rows('SELECT * FROM users WHERE id=?', (user_id,))
    return users[0] if users else None
