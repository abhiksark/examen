# src/examen/store/queries.py
"""Read and maintenance queries used by the CLI.

Keeps SQL in the store layer, so the schema has one home: the migration
files plus this package. CLI commands format; these functions fetch.
"""

from __future__ import annotations

import json
import sqlite3

SessionSummaryRow = tuple[str, str, str | None, float | None, float | None, int | None]

# (label, topic_score, topic_calibration, files) for one topic's latest session.
WeakTopicRow = tuple[str, float, float, list[str]]


def repo_by_path(
    conn: sqlite3.Connection, canonical_path: str
) -> tuple[int, str] | None:
    """Return (repo_id, display_name) for a canonical path, or None."""
    row = conn.execute(
        "SELECT repo_id, display_name FROM repo WHERE canonical_path = ?",
        (canonical_path,),
    ).fetchone()
    return (row[0], row[1]) if row is not None else None


def list_repos(conn: sqlite3.Connection) -> list[tuple[int, str, str]]:
    """All repos as (repo_id, canonical_path, display_name), by display name."""
    return list(
        conn.execute(
            "SELECT repo_id, canonical_path, display_name FROM repo "
            "ORDER BY display_name"
        ).fetchall()
    )


def recent_sessions(
    conn: sqlite3.Connection, *, repo_id: int, limit: int
) -> list[SessionSummaryRow]:
    """Most recent sessions for a repo, newest first."""
    return list(
        conn.execute(
            "SELECT session_id, started_at, completed_at, overall_score, "
            "overall_calibration, total_questions_shown "
            "FROM session WHERE repo_id = ? ORDER BY started_at DESC LIMIT ?",
            (repo_id, limit),
        ).fetchall()
    )


def score_trend(
    conn: sqlite3.Connection, *, repo_id: int, topic_label: str | None = None
) -> list[tuple[str, float]]:
    """(generated_at, score) points in time order — overall, or one topic."""
    if topic_label is not None:
        rows = conn.execute(
            """
            SELECT s.generated_at, ts.topic_score
            FROM topic_session ts
            JOIN session s USING(session_id)
            JOIN topic t USING(topic_id)
            WHERE t.repo_id = ? AND t.current_label = ?
            ORDER BY s.generated_at
            """,
            (repo_id, topic_label),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT generated_at, overall_score FROM session "
            "WHERE repo_id = ? AND overall_score IS NOT NULL ORDER BY generated_at",
            (repo_id,),
        ).fetchall()
    return list(rows)


def weakest_topics(
    conn: sqlite3.Connection, *, repo_id: int, limit: int
) -> list[WeakTopicRow]:
    """The repo's weakest topics, worst score first, from each topic's most
    recent session. Returns (label, score, calibration, files) per topic."""
    rows = conn.execute(
        """
        SELECT t.topic_id, t.current_label, ts.topic_score, ts.topic_calibration,
               ts.cluster_file_set_json, s.generated_at
        FROM topic t
        JOIN topic_session ts ON ts.topic_id = t.topic_id
        JOIN session s ON s.session_id = ts.session_id
        WHERE t.repo_id = ?
        ORDER BY s.generated_at DESC
        """,
        (repo_id,),
    ).fetchall()
    latest: dict[int, WeakTopicRow] = {}
    for topic_id, label, score, calib, files_json, _generated_at in rows:
        if topic_id in latest:
            continue  # most recent session per topic wins (rows are DESC by time)
        try:
            files = json.loads(files_json)
        except (json.JSONDecodeError, TypeError):
            files = []
        latest[topic_id] = (label, score, calib, files)
    ranked = sorted(latest.values(), key=lambda r: r[1])  # score ascending
    return ranked[:limit]


def completed_sessions_before(
    conn: sqlite3.Connection, *, cutoff_iso: str
) -> list[str]:
    """IDs of completed sessions started before the cutoff."""
    return [
        r[0]
        for r in conn.execute(
            "SELECT session_id FROM session "
            "WHERE started_at < ? AND completed_at IS NOT NULL",
            (cutoff_iso,),
        ).fetchall()
    ]


def delete_sessions(conn: sqlite3.Connection, session_ids: list[str]) -> None:
    """Delete sessions and their dependent rows. No-op for an empty list."""
    if not session_ids:
        return
    placeholders = ",".join("?" * len(session_ids))
    conn.execute(
        f"DELETE FROM answer WHERE session_id IN ({placeholders})", session_ids
    )
    conn.execute(
        f"DELETE FROM topic_session WHERE session_id IN ({placeholders})", session_ids
    )
    conn.execute(
        f"DELETE FROM session WHERE session_id IN ({placeholders})", session_ids
    )
