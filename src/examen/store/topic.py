# src/examen/store/topic.py
"""Topic stability: match incoming topics against historical via Jaccard."""

from __future__ import annotations

import hashlib
import json
import sqlite3

from examen.adaptive.scoring import jaccard_similarity

JACCARD_THRESHOLD = 0.6


def _stable_key(files: list[str]) -> str:
    """Deterministic hash of a sorted file set."""
    canonical = "\n".join(sorted(set(files)))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def _historical_topics_with_filesets(
    conn: sqlite3.Connection, *, repo_id: int
) -> list[tuple[int, set[str]]]:
    """Return (topic_id, file_set) for each existing topic in this repo,
    using the most recent topic_session's cluster_file_set_json."""
    cur = conn.execute(
        """
        SELECT t.topic_id, ts.cluster_file_set_json
        FROM topic t
        JOIN topic_session ts ON ts.topic_id = t.topic_id
        JOIN session s ON s.session_id = ts.session_id
        WHERE t.repo_id = ?
        ORDER BY s.generated_at DESC
        """,
        (repo_id,),
    )
    seen: dict[int, set[str]] = {}
    for topic_id, fileset_json in cur.fetchall():
        if topic_id in seen:
            continue  # use only the most recent file set per topic
        try:
            files = json.loads(fileset_json)
            seen[topic_id] = set(files)
        except json.JSONDecodeError:
            continue
    return list(seen.items())


def resolve_topic(
    conn: sqlite3.Connection,
    *,
    repo_id: int,
    label: str,
    files: list[str],
) -> tuple[int, bool]:
    """Return (topic_id, was_newly_created).

    Matching priority:
    1. Exact stable_key match (same sorted file set) → inherit existing topic.
    2. Historical topic_session Jaccard >= JACCARD_THRESHOLD → inherit that topic.
    3. No match → create a new topic row.
    """
    key = _stable_key(files)

    # Check for exact stable_key match first.
    existing = conn.execute(
        "SELECT topic_id FROM topic WHERE repo_id = ? AND stable_key = ?",
        (repo_id, key),
    ).fetchone()
    if existing is not None:
        topic_id: int = existing[0]
        conn.execute(
            "UPDATE topic SET current_label = ? WHERE topic_id = ?",
            (label, topic_id),
        )
        return topic_id, False

    # Try Jaccard matching against topics that have historical topic_session data.
    incoming_set = set(files)
    historical = _historical_topics_with_filesets(conn, repo_id=repo_id)

    best_match: int | None = None
    best_score = 0.0
    for tid, hist_set in historical:
        score = jaccard_similarity(incoming_set, hist_set)
        if score > best_score:
            best_score = score
            best_match = tid

    if best_match is not None and best_score >= JACCARD_THRESHOLD:
        conn.execute(
            "UPDATE topic SET current_label = ? WHERE topic_id = ?",
            (label, best_match),
        )
        return best_match, False

    # No match — create a new topic.
    conn.execute(
        "INSERT INTO topic(repo_id, stable_key, current_label) VALUES(?, ?, ?) "
        "ON CONFLICT(repo_id, stable_key) DO UPDATE SET current_label = excluded.current_label",
        (repo_id, key, label),
    )
    row = conn.execute(
        "SELECT topic_id FROM topic WHERE repo_id = ? AND stable_key = ?",
        (repo_id, key),
    ).fetchone()
    return row[0], True
