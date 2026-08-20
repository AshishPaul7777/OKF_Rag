"""
SQLite manifest + links storage.

Tables:
  manifest(file_id, name, modified_time, content_hash, status, last_processed_at)
  links(source_file_id, target_ref)
  sync_state(key, value)   -- stores the Drive changes.list startPageToken
"""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

from app.config import SQLITE_DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS manifest (
    file_id           TEXT PRIMARY KEY,
    name              TEXT NOT NULL,
    modified_time     TEXT,
    content_hash      TEXT,
    status            TEXT NOT NULL DEFAULT 'active',  -- active | deleted
    last_processed_at TEXT
);

CREATE TABLE IF NOT EXISTS links (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    source_file_id TEXT NOT NULL,
    source_name    TEXT NOT NULL,
    target_ref     TEXT NOT NULL,
    FOREIGN KEY (source_file_id) REFERENCES manifest(file_id)
);
CREATE INDEX IF NOT EXISTS idx_links_source ON links(source_file_id);
CREATE INDEX IF NOT EXISTS idx_links_source_name ON links(source_name);
CREATE INDEX IF NOT EXISTS idx_links_target ON links(target_ref);

CREATE TABLE IF NOT EXISTS sync_state (
    key   TEXT PRIMARY KEY,
    value TEXT
);
"""


@contextmanager
def get_conn():
    conn = sqlite3.connect(SQLITE_DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript(SCHEMA)


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------- manifest ----------

def get_manifest_entry(conn, file_id: str):
    row = conn.execute("SELECT * FROM manifest WHERE file_id = ?", (file_id,)).fetchone()
    return dict(row) if row else None


def upsert_manifest_entry(conn, file_id: str, name: str, modified_time: str,
                           content_hash: str, status: str = "active"):
    conn.execute(
        """
        INSERT INTO manifest (file_id, name, modified_time, content_hash, status, last_processed_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(file_id) DO UPDATE SET
            name = excluded.name,
            modified_time = excluded.modified_time,
            content_hash = excluded.content_hash,
            status = excluded.status,
            last_processed_at = excluded.last_processed_at
        """,
        (file_id, name, modified_time, content_hash, status, utcnow_iso()),
    )


def mark_manifest_deleted(conn, file_id: str):
    conn.execute(
        "UPDATE manifest SET status = 'deleted', last_processed_at = ? WHERE file_id = ?",
        (utcnow_iso(), file_id),
    )


# ---------- links ----------

def replace_links_for_file(conn, source_file_id: str, source_name: str, targets: list[str]):
    """Delete old outbound links for this file, then insert the current set."""
    conn.execute("DELETE FROM links WHERE source_file_id = ?", (source_file_id,))
    conn.executemany(
        "INSERT INTO links (source_file_id, source_name, target_ref) VALUES (?, ?, ?)",
        [(source_file_id, source_name, target) for target in targets],
    )


def get_linked_targets(conn, source_name: str) -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT target_ref FROM links WHERE source_name = ?", (source_name,)
    ).fetchall()
    return [r["target_ref"] for r in rows]


def find_file_id_by_name(conn, name: str):
    row = conn.execute(
        "SELECT file_id FROM manifest WHERE name = ? AND status = 'active'", (name,)
    ).fetchone()
    return row["file_id"] if row else None


# ---------- sync_state ----------

def get_sync_state(conn, key: str):
    row = conn.execute("SELECT value FROM sync_state WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_sync_state(conn, key: str, value: str):
    conn.execute(
        """
        INSERT INTO sync_state (key, value) VALUES (?, ?)
        ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """,
        (key, value),
    )
