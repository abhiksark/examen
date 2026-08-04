# src/examen/store/queries.py
"""Read and maintenance queries used by the CLI.

Keeps SQL in the store layer, so the schema has one home: the migration
files plus this package. CLI commands format; these functions fetch.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass

SessionSummaryRow = tuple[
    str,
    str | None,
    str | None,
    float | None,
    float | None,
    float | None,
    int | None,
]

# (label, accuracy, calibration_bias, files) for one topic's latest session.
WeakTopicRow = tuple[str, float, float, list[str]]


@dataclass(frozen=True)
class OrphanCleanupResult:
    """Counts of unreferenced topic and repository rows removed."""

    topics_deleted: int
    repos_deleted: int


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
            "SELECT session_id, started_at, completed_at, "
            "COALESCE(overall_accuracy, ("
            "  SELECT AVG(a.correctness) FROM answer a "
            "  WHERE a.session_id = session.session_id"
            ")) AS accuracy, overall_score, overall_calibration, "
            "total_questions_shown "
            "FROM session WHERE repo_id = ? "
            "ORDER BY COALESCE(started_at, generated_at) DESC, session_id DESC LIMIT ?",
            (repo_id, limit),
        ).fetchall()
    )


def score_trend(
    conn: sqlite3.Connection, *, repo_id: int, topic_label: str | None = None
) -> list[tuple[str, float]]:
    """(generated_at, accuracy) points in time order — overall, or one topic."""
    if topic_label is not None:
        rows = conn.execute(
            """
            SELECT COALESCE(s.completed_at, s.started_at, s.generated_at) AS attempt_at,
                   COALESCE(ts.topic_accuracy, (
                       SELECT AVG(a.correctness) FROM answer a
                       WHERE a.session_id = ts.session_id
                         AND a.topic_id = ts.topic_id
                   ), 0.0) AS accuracy
            FROM topic_session ts
            JOIN session s USING(session_id)
            JOIN topic t USING(topic_id)
            WHERE t.repo_id = ? AND t.current_label = ?
              AND s.completed_at IS NOT NULL
            ORDER BY attempt_at, s.session_id
            """,
            (repo_id, topic_label),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT COALESCE(completed_at, started_at, generated_at) AS attempt_at, "
            "COALESCE(overall_accuracy, ("
            "  SELECT AVG(a.correctness) FROM answer a "
            "  WHERE a.session_id = session.session_id"
            "), 0.0) AS accuracy FROM session "
            "WHERE repo_id = ? AND completed_at IS NOT NULL "
            "ORDER BY attempt_at, session_id",
            (repo_id,),
        ).fetchall()
    return list(rows)


def weakest_topics(
    conn: sqlite3.Connection, *, repo_id: int, limit: int
) -> list[WeakTopicRow]:
    """The repo's weakest topics by accuracy from each topic's latest session.

    Returns ``(label, accuracy, calibration_bias, files)`` per topic.
    """
    rows = conn.execute(
        """
        SELECT t.topic_id, t.current_label,
               COALESCE(ts.topic_accuracy, (
                   SELECT AVG(a.correctness) FROM answer a
                   WHERE a.session_id = ts.session_id
                     AND a.topic_id = ts.topic_id
               ), 0.0) AS accuracy,
               ts.topic_calibration,
               ts.cluster_file_set_json,
               COALESCE(s.completed_at, s.started_at, s.generated_at) AS attempt_at,
               s.session_id
        FROM topic t
        JOIN topic_session ts ON ts.topic_id = t.topic_id
        JOIN session s ON s.session_id = ts.session_id
        WHERE t.repo_id = ? AND s.completed_at IS NOT NULL
        ORDER BY attempt_at DESC, s.session_id DESC
        """,
        (repo_id,),
    ).fetchall()
    latest: dict[int, WeakTopicRow] = {}
    for topic_id, label, accuracy, calib, files_json, _attempt_at, _session_id in rows:
        if topic_id in latest:
            continue  # most recent session per topic wins (rows are DESC by time)
        try:
            files = json.loads(files_json)
        except (json.JSONDecodeError, TypeError):
            files = []
        latest[topic_id] = (label, accuracy, calib, files)
    ranked = sorted(latest.values(), key=lambda row: row[1])
    return ranked[:limit]


def completed_sessions_before(
    conn: sqlite3.Connection, *, cutoff_iso: str
) -> list[str]:
    """IDs of completed sessions started before the cutoff."""
    return [
        r[0]
        for r in conn.execute(
            "SELECT session_id FROM session "
            "WHERE COALESCE(started_at, generated_at) < ? "
            "AND completed_at IS NOT NULL",
            (cutoff_iso,),
        ).fetchall()
    ]


def abandoned_sessions_before(
    conn: sqlite3.Connection, *, cutoff_iso: str
) -> list[str]:
    """IDs of unfinished sessions started before the cutoff.

    ``generated_at`` is a fallback for legacy rows whose ``started_at`` is
    missing. Completed history is always excluded.
    """
    return [
        row[0]
        for row in conn.execute(
            "SELECT session_id FROM session "
            "WHERE completed_at IS NULL "
            "AND COALESCE(started_at, generated_at) < ?",
            (cutoff_iso,),
        ).fetchall()
    ]


def cleanup_orphans(conn: sqlite3.Connection) -> OrphanCleanupResult:
    """Delete topics and repos no longer referenced by any stored session data."""
    topics_deleted = conn.execute(
        """
        DELETE FROM topic
        WHERE NOT EXISTS (
            SELECT 1 FROM topic_session WHERE topic_session.topic_id = topic.topic_id
        )
        AND NOT EXISTS (
            SELECT 1 FROM answer WHERE answer.topic_id = topic.topic_id
        )
        AND NOT EXISTS (
            SELECT 1 FROM session
            WHERE session.repo_id = topic.repo_id
              AND session.completed_at IS NULL
        )
        """
    ).rowcount
    repos_deleted = conn.execute(
        """
        DELETE FROM repo
        WHERE NOT EXISTS (
            SELECT 1 FROM session WHERE session.repo_id = repo.repo_id
        )
        """
    ).rowcount
    return OrphanCleanupResult(
        topics_deleted=max(topics_deleted, 0),
        repos_deleted=max(repos_deleted, 0),
    )


def delete_sessions(
    conn: sqlite3.Connection, session_ids: list[str]
) -> OrphanCleanupResult:
    """Atomically delete sessions, dependents, and newly orphaned rows."""
    if not session_ids:
        return OrphanCleanupResult(topics_deleted=0, repos_deleted=0)
    owns_transaction = not conn.in_transaction
    savepoint = "examen_delete_sessions"
    if owns_transaction:
        conn.execute("BEGIN IMMEDIATE")
    else:
        conn.execute(f"SAVEPOINT {savepoint}")
    try:
        placeholders = ",".join("?" * len(session_ids))
        affected_repo_ids = [
            row[0]
            for row in conn.execute(
                f"SELECT DISTINCT repo_id FROM session "
                f"WHERE session_id IN ({placeholders})",
                session_ids,
            ).fetchall()
        ]
        conn.execute(
            f"DELETE FROM answer WHERE session_id IN ({placeholders})", session_ids
        )
        conn.execute(
            f"DELETE FROM topic_session WHERE session_id IN ({placeholders})", session_ids
        )
        conn.execute(
            f"DELETE FROM session WHERE session_id IN ({placeholders})", session_ids
        )
        if affected_repo_ids:
            repo_placeholders = ",".join("?" * len(affected_repo_ids))
            conn.execute(
                "UPDATE repo SET last_session_at = ("
                "SELECT MAX(completed_at) FROM session "
                "WHERE session.repo_id = repo.repo_id"
                f") WHERE repo_id IN ({repo_placeholders})",
                affected_repo_ids,
            )
        result = cleanup_orphans(conn)
        if owns_transaction:
            conn.commit()
        else:
            conn.execute(f"RELEASE SAVEPOINT {savepoint}")
        return result
    except Exception:
        if owns_transaction:
            conn.rollback()
        else:
            conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
            conn.execute(f"RELEASE SAVEPOINT {savepoint}")
        raise
