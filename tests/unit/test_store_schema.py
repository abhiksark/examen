# tests/unit/test_store_schema.py
"""Tests for SQLite store schema and migrations."""

from pathlib import Path

from examen.store.schema import SCHEMA_VERSION, open_db


def test_open_db_creates_file(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    conn = open_db(db_path)
    assert db_path.exists()
    cur = conn.execute("SELECT value FROM schema_meta WHERE key = 'schema_version'")
    assert cur.fetchone()[0] == str(SCHEMA_VERSION)
    conn.close()


def test_open_db_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    conn = open_db(db_path)
    conn.close()
    conn2 = open_db(db_path)
    cur = conn2.execute("SELECT value FROM schema_meta WHERE key = 'schema_version'")
    assert cur.fetchone()[0] == str(SCHEMA_VERSION)
    conn2.close()


def test_open_db_enables_wal(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    conn = open_db(db_path)
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode.lower() == "wal"
    conn.close()


def test_all_tables_exist(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    conn = open_db(db_path)
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    names = {r[0] for r in rows}
    assert {"answer", "repo", "schema_meta", "session", "topic", "topic_session"} <= names
    conn.close()


def test_foreign_keys_enabled(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    conn = open_db(db_path)
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    conn.close()
