# src/examen/store/repo.py
"""Repo registry CRUD."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class RepoRecord:
    repo_id: int
    canonical_path: str
    display_name: str


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def upsert_repo(
    conn: sqlite3.Connection,
    *,
    canonical_path: str,
    display_name: str,
) -> RepoRecord:
    """Insert a repo or update display_name if it already exists."""
    now = _now_iso()
    cur = conn.execute(
        "SELECT repo_id FROM repo WHERE canonical_path = ?",
        (canonical_path,),
    )
    row = cur.fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO repo(canonical_path, display_name, first_seen_at) "
            "VALUES (?, ?, ?)",
            (canonical_path, display_name, now),
        )
        repo_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    else:
        repo_id = row[0]
        conn.execute(
            "UPDATE repo SET display_name = ? WHERE repo_id = ?",
            (display_name, repo_id),
        )
    return RepoRecord(repo_id=repo_id, canonical_path=canonical_path, display_name=display_name)
