# src/examen/store/schema.py
"""Open and migrate the Examen history database."""

from __future__ import annotations

import sqlite3
from importlib import resources
from pathlib import Path

SCHEMA_VERSION = 1
BUSY_TIMEOUT_MS = 5000


def _current_schema_version(conn: sqlite3.Connection) -> int | None:
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_meta'"
    )
    if cur.fetchone() is None:
        return None
    row = conn.execute(
        "SELECT value FROM schema_meta WHERE key = 'schema_version'"
    ).fetchone()
    return int(row[0]) if row else None


def _apply_migration(conn: sqlite3.Connection, sql_filename: str) -> None:
    sql = (
        resources.files("examen.store.migrations")
        .joinpath(sql_filename)
        .read_text(encoding="utf-8")
    )
    conn.executescript(sql)
    conn.commit()


def open_db(path: Path) -> sqlite3.Connection:
    """Open (and migrate if needed) the SQLite history db at path.

    Returns an open sqlite3.Connection in WAL mode with foreign keys enabled.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), isolation_level=None)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    conn.execute("PRAGMA foreign_keys = ON")

    version = _current_schema_version(conn)
    if version is None:
        _apply_migration(conn, "v1_initial.sql")
    elif version > SCHEMA_VERSION:
        conn.close()
        raise RuntimeError(
            f"History db at {path} is schema_version={version}, "
            f"but this runner supports {SCHEMA_VERSION}. Upgrade examen."
        )
    # Future: v1 -> v2 migrations would go here.

    return conn
