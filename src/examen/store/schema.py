# src/examen/store/schema.py
"""Open and migrate the Examen history database."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from importlib import resources
from pathlib import Path
from uuid import uuid4

SCHEMA_VERSION = 2
BUSY_TIMEOUT_MS = 5000

_MIGRATIONS = {
    1: "v1_initial.sql",
    2: "v2_session_snapshots.sql",
}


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


def _migration_statements(sql: str) -> list[str]:
    """Split migration SQL without breaking trigger bodies at inner semicolons."""
    statements: list[str] = []
    pending = ""
    for line in sql.splitlines(keepends=True):
        pending += line
        if sqlite3.complete_statement(pending):
            statement = pending.strip()
            if statement:
                statements.append(statement)
            pending = ""
    if pending.strip():
        raise RuntimeError("migration SQL ends with an incomplete statement")
    return statements


def _apply_migration(conn: sqlite3.Connection, sql_filename: str) -> None:
    """Apply one migration inside the caller's transaction."""
    sql = (
        resources.files("examen.store.migrations")
        .joinpath(sql_filename)
        .read_text(encoding="utf-8")
    )
    for statement in _migration_statements(sql):
        conn.execute(statement)


def _migrate(conn: sqlite3.Connection, *, location: str) -> None:
    """Bring an open database connection up to the supported schema version."""
    version = _current_schema_version(conn)
    if version is not None and version > SCHEMA_VERSION:
        raise RuntimeError(
            f"History db at {location} is schema_version={version}, "
            f"but this runner supports {SCHEMA_VERSION}. Upgrade examen."
        )
    if version == SCHEMA_VERSION:
        return

    # The optimistic read above keeps normal request-time opens cheap. Only an
    # actual first open or upgrade takes the exclusive migration lock. Re-read
    # after acquiring it because another process may have migrated while this
    # connection waited.
    conn.execute("BEGIN EXCLUSIVE")
    try:
        version = _current_schema_version(conn)
        if version is None:
            _apply_migration(conn, _MIGRATIONS[1])
            version = 1
        if version > SCHEMA_VERSION:
            raise RuntimeError(
                f"History db at {location} is schema_version={version}, "
                f"but this runner supports {SCHEMA_VERSION}. Upgrade examen."
            )
        while version < SCHEMA_VERSION:
            next_version = version + 1
            _apply_migration(conn, _MIGRATIONS[next_version])
            version = next_version
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def open_db(path: Path) -> sqlite3.Connection:
    """Open (and migrate if needed) the SQLite history db at path.

    Returns an open sqlite3.Connection in WAL mode with foreign keys enabled.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), isolation_level=None)
    conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        _migrate(conn, location=str(path))
    except Exception:
        conn.close()
        raise
    conn.execute("PRAGMA journal_mode = WAL")

    return conn


def open_db_ephemeral(
    name: str | None = None,
) -> tuple[Callable[[], sqlite3.Connection], sqlite3.Connection]:
    """Create and migrate a named shared-cache in-memory database.

    Returns (open_fn, seed_conn). open_fn yields fresh connections that all
    see the same data. The caller MUST keep seed_conn alive for the lifetime
    of the database: SQLite tears down a shared-cache :memory: database the
    moment its last connection closes, schema and all.
    """
    database_name = name or f"examen_ephemeral_{uuid4().hex}"
    uri = f"file:{database_name}?mode=memory&cache=shared"

    def _open() -> sqlite3.Connection:
        conn = sqlite3.connect(
            uri, uri=True, isolation_level=None, check_same_thread=False,
        )
        conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    seed_conn = sqlite3.connect(
        uri, uri=True, isolation_level=None, check_same_thread=False,
    )
    seed_conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    seed_conn.execute("PRAGMA foreign_keys = ON")
    try:
        _migrate(seed_conn, location=uri)
    except Exception:
        seed_conn.close()
        raise
    seed_conn.execute("PRAGMA journal_mode = WAL")

    return _open, seed_conn
