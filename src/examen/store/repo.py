# src/examen/store/repo.py
"""Repo registry CRUD."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass
class RepoRecord:
    repo_id: int
    canonical_path: str
    display_name: str


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def upsert_repo(
    conn: sqlite3.Connection,
    *,
    canonical_path: str,
    display_name: str,
) -> RepoRecord:
    """Insert a repo or update display_name if it already exists."""
    now = _now_iso()
    conn.execute(
        "INSERT INTO repo(canonical_path, display_name, first_seen_at) "
        "VALUES (?, ?, ?) "
        "ON CONFLICT(canonical_path) DO UPDATE SET "
        "display_name = excluded.display_name",
        (canonical_path, display_name, now),
    )
    repo_id = conn.execute(
        "SELECT repo_id FROM repo WHERE canonical_path = ?",
        (canonical_path,),
    ).fetchone()[0]
    return RepoRecord(repo_id=repo_id, canonical_path=canonical_path, display_name=display_name)
