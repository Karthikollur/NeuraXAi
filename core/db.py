"""Open the local SQLite database and migrate legacy memory on first use."""

import json
import logging
import os
import sqlite3
import time


TIMEOUT = 5.0
DEFAULT_SESSION = 1
_LOG = logging.getLogger(__name__)


def connect(path, legacy_json=None) -> sqlite3.Connection:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, timeout=TIMEOUT, isolation_level=None)
    try:
        # ponytail: The default rollback journal is enough for one local process.
        # Switch to WAL if reads need to run during long writes.
        conn.execute("PRAGMA foreign_keys = ON")
        if _user_version(conn) == 0:
            _initialize(conn, legacy_json)
    except BaseException:
        conn.close()
        raise
    return conn


def _user_version(conn):
    return conn.execute("PRAGMA user_version").fetchone()[0]


def _initialize(conn, legacy_json):
    imported = False
    conn.execute("BEGIN IMMEDIATE")
    try:
        # Another connection may have initialized the database while we waited.
        if _user_version(conn) == 0:
            _create_schema(conn)
            if legacy_json is not None:
                legacy_json = os.fspath(legacy_json)
                imported = _import_legacy(conn, legacy_json)
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise

    if imported:
        try:
            os.replace(legacy_json, legacy_json + ".bak")
        except OSError as err:
            _LOG.warning("Could not back up imported memory file %s: %s", legacy_json, err)


def _create_schema(conn):
    conn.execute("""
        CREATE TABLE sessions (
            id INTEGER PRIMARY KEY,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("CREATE INDEX messages_session_id_id ON messages(session_id, id)")
    conn.execute("""
        CREATE TABLE facts (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("INSERT INTO sessions (id, title) VALUES (?, 'Default')", (DEFAULT_SESSION,))
    conn.execute("PRAGMA user_version = 1")


def _import_legacy(conn, path):
    try:
        with open(path, "r", encoding="utf-8") as source:
            data = json.load(source)
    except FileNotFoundError:
        return False
    except (json.JSONDecodeError, UnicodeDecodeError):
        data = None

    if not _is_valid(data):
        _backup_corrupt(path)
        return False

    conn.executemany(
        "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
        (
            (DEFAULT_SESSION, _as_text(message["role"]), _as_text(message["content"]))
            for message in data.get("history", [])
        ),
    )
    conn.executemany(
        "INSERT INTO facts (key, value) VALUES (?, ?)",
        ((key, _as_text(value)) for key, value in data.get("facts", {}).items()),
    )
    return True


def _as_text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _is_valid(data) -> bool:
    # Missing keys are fine, and every history entry must have a role and content.
    if not isinstance(data, dict):
        return False
    if not isinstance(data.get("facts", {}), dict):
        return False
    history = data.get("history", [])
    return isinstance(history, list) and all(
        isinstance(m, dict) and "role" in m and "content" in m for m in history
    )


def _backup_corrupt(path):
    """Move an unreadable file aside so its bytes are never overwritten."""
    os.replace(path, f"{path}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}")
