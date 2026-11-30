import os
from contextlib import closing

from core import config, db


MEMORY_FILE = os.path.join(config.DATA_DIR, "memory.json")


def db_path():
    # ponytail: Derive this on every call so tests that patch MEMORY_FILE get a private DB.
    return os.path.join(os.path.dirname(MEMORY_FILE), "neuraxai.db")


def load_memory():
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn, conn:
        conn.execute("BEGIN")
        facts = dict(conn.execute("SELECT key, value FROM facts"))
        history = [
            {"role": role, "content": content}
            for role, content in conn.execute(
                "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id",
                (db.DEFAULT_SESSION,),
            )
        ]
    return {"facts": facts, "history": history}


def save_message(role: str, content: str):
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        conn.execute(
            "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
            (db.DEFAULT_SESSION, role, content),
        )


def get_history():
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id = ? ORDER BY id DESC LIMIT 10",
            (db.DEFAULT_SESSION,),
        ).fetchall()
    return "\n".join(
        f"{'User' if role == 'user' else 'Assistant'}: {content}"
        for role, content in reversed(rows)
    )


def save_user_name(name: str):
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        conn.execute(
            """
            INSERT INTO facts (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=CURRENT_TIMESTAMP
            """,
            ("user_name", name.strip()),
        )


def get_user_name():
    with closing(db.connect(db_path(), MEMORY_FILE)) as conn:
        row = conn.execute("SELECT value FROM facts WHERE key = ?", ("user_name",)).fetchone()
    return row[0] if row else None
