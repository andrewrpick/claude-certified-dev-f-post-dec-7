"""SQLite connection and schema initialization utilities."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from ccdvf_prep.blueprint import DEFAULT_DB_PATH

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled and Row factory configured."""
    path_str = str(db_path)
    if path_str != ":memory:":
        Path(path_str).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path_str, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Initialize database tables and indexes idempotently from schema.sql."""
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    # Lightweight migration guard for existing local DBs created before last_correct_session_id
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(review_state)").fetchall()}
    if "last_correct_session_id" not in columns:
        conn.execute(
            "ALTER TABLE review_state ADD COLUMN last_correct_session_id "
            "TEXT REFERENCES sessions (id) ON DELETE SET NULL"
        )
    conn.commit()
