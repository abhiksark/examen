# tests/unit/test_codegraph_client.py
"""Tests for codegraph client wrapper (uses a stubbed SQLite shaped like our expected schema)."""

import sqlite3
from pathlib import Path

import pytest

from examen.codegraph.client import (
    CodegraphClient,
    CodegraphNotBuiltError,
)


def _build_stub_graph(path: Path) -> None:
    """Create a tiny SQLite resembling the impact tables we query."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.executescript("""
        CREATE TABLE impact (
          symbol TEXT NOT NULL,
          affected_file TEXT NOT NULL,
          depth INTEGER NOT NULL
        );
        INSERT INTO impact VALUES('Session.user_id', 'src/auth/session.py', 1);
        INSERT INTO impact VALUES('Session.user_id', 'src/auth/middleware.py', 1);
        INSERT INTO impact VALUES('Session.user_id', 'src/api/users.py', 2);
    """)
    conn.commit()
    conn.close()


def test_client_raises_when_db_missing(tmp_path: Path) -> None:
    with pytest.raises(CodegraphNotBuiltError):
        CodegraphClient(repo_root=tmp_path)


def test_client_opens_when_db_present(tmp_path: Path) -> None:
    db = tmp_path / ".code-review-graph" / "codegraph.db"
    _build_stub_graph(db)
    client = CodegraphClient(repo_root=tmp_path)
    assert client.is_built() is True
    client.close()


def test_get_impact_radius(tmp_path: Path) -> None:
    db = tmp_path / ".code-review-graph" / "codegraph.db"
    _build_stub_graph(db)
    client = CodegraphClient(repo_root=tmp_path)
    affected = client.get_impact_radius("Session.user_id")
    assert affected == {"src/auth/session.py", "src/auth/middleware.py", "src/api/users.py"}
    client.close()


def test_get_impact_radius_unknown_symbol(tmp_path: Path) -> None:
    db = tmp_path / ".code-review-graph" / "codegraph.db"
    _build_stub_graph(db)
    client = CodegraphClient(repo_root=tmp_path)
    assert client.get_impact_radius("Nonexistent.symbol") == set()
    client.close()


def test_get_impact_radius_handles_missing_table(tmp_path: Path) -> None:
    """If the real codegraph schema doesn't have an 'impact' table, returns empty set.

    Guards against crashing when schema differs from expected.
    """
    db = tmp_path / ".code-review-graph" / "codegraph.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    # Create a db with no 'impact' table (simulates a different real schema)
    conn = sqlite3.connect(str(db))
    conn.executescript("CREATE TABLE other (x INTEGER);")
    conn.commit()
    conn.close()
    client = CodegraphClient(repo_root=tmp_path)
    assert client.get_impact_radius("anything") == set()
    client.close()
