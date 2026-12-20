"""SQLite data-access layer for QuickNote. All queries are parameterized."""
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("QUICKNOTE_DB", os.path.join(BASE_DIR, "notes.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    text TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    pinned INTEGER NOT NULL DEFAULT 0
);
"""


def get_connection(db_path=None):
    conn = sqlite3.connect(db_path or DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path=None):
    """Create the table if needed and migrate older DBs lacking `pinned`."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA)
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(notes)")]
        if "pinned" not in cols:
            conn.execute("ALTER TABLE notes ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0")
        conn.commit()
    finally:
        conn.close()


def _row(r):
    return {
        "id": r["id"],
        "text": r["text"],
        # SQLite CURRENT_TIMESTAMP is UTC; mark it so browsers parse it correctly.
        "created_at": r["created_at"].replace(" ", "T") + "Z",
        "pinned": bool(r["pinned"]),
    }


def create_note(text):
    conn = get_connection()
    try:
        cur = conn.execute("INSERT INTO notes (text) VALUES (?)", (text,))
        conn.commit()
        r = conn.execute("SELECT * FROM notes WHERE id = ?", (cur.lastrowid,)).fetchone()
        return _row(r)
    finally:
        conn.close()


def list_notes(search=None):
    """Pinned first, then newest first."""
    conn = get_connection()
    try:
        sql = "SELECT * FROM notes"
        params = ()
        if search:
            escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            sql += " WHERE text LIKE ? ESCAPE '\\'"
            params = (f"%{escaped}%",)
        sql += " ORDER BY pinned DESC, created_at DESC, id DESC"
        return [_row(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def count_notes():
    conn = get_connection()
    try:
        return conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
    finally:
        conn.close()


def delete_note(note_id):
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def set_pinned(note_id, pinned):
    conn = get_connection()
    try:
        cur = conn.execute("UPDATE notes SET pinned = ? WHERE id = ?", (1 if pinned else 0, note_id))
        conn.commit()
        if cur.rowcount == 0:
            return None
        return _row(conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone())
    finally:
        conn.close()
