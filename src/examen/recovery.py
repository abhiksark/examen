# src/examen/recovery.py
"""Reconstruct unfinished quiz sessions from durable SQLite state."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from typing import Literal

from examen.artifact.types import Artifact
from examen.results import finalize_results, load_session_artifact
from examen.runtime import SessionReplayError, replay_session
from examen.sessions import SessionRegistry
from examen.store.session import (
    get_current_question,
    get_session_artifact_json,
    list_answers,
    set_current_question,
)

RestoreStatus = Literal["live", "completed", "unavailable"]


def _metadata_matches_snapshot(
    session_id: str,
    row: sqlite3.Row | tuple[object, ...],
    artifact: Artifact,
) -> bool:
    return bool(
        artifact["repo"]["commit"] == row[1]
        and artifact["mode"]["kind"] == row[2]
        and artifact["generated_at"] == row[3]
        and artifact["generator"]["model"] == row[4]
        and artifact["generator"]["codegraph_version"] == row[5]
        and session_id.startswith(f"{artifact['quiz_id']}-")
    )


def restore_session(
    *,
    open_db: Callable[[], sqlite3.Connection],
    sessions: SessionRegistry,
    session_id: str,
) -> RestoreStatus:
    """Rebuild one unfinished live-session cache, failing closed on drift."""
    conn = open_db()
    try:
        # Serialize the entire read/replay/reconcile sequence with submitters in
        # this or another process. Re-reading only before the write permits a
        # stale restorer to move durable progress backward.
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT completed_at, commit_sha, mode_kind, generated_at, "
            "generator_model, codegraph_version "
            "FROM session WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if row is None:
            return "unavailable"
        if row[0] is not None:
            return "completed"
        if get_session_artifact_json(conn, session_id=session_id) is None:
            return "unavailable"

        artifact, _artifact_error = load_session_artifact(
            conn,
            session_id=session_id,
        )
        if artifact is None or not _metadata_matches_snapshot(session_id, row, artifact):
            return "unavailable"
        answers = list_answers(conn, session_id=session_id)
        try:
            replayed = replay_session(artifact, answers)
        except SessionReplayError:
            return "unavailable"

        current_question = replayed.current_question
        if current_question is None:
            try:
                finalize_results(
                    conn,
                    session_id=session_id,
                    artifact=artifact,
                    state=replayed.state,
                )
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            return "completed"

        persisted = get_current_question(conn, session_id=session_id)
        last_answered_id = answers[-1].question_id if answers else None
        if (
            persisted is not None
            and persisted.question_id != current_question["id"]
            and persisted.question_id != last_answered_id
        ):
            return "unavailable"
        current = set_current_question(
            conn,
            session_id=session_id,
            question_id=current_question["id"],
            shown_at=(
                persisted.shown_at
                if persisted is not None
                and persisted.question_id == current_question["id"]
                else None
            ),
        )
        if current is None:
            return "unavailable"
        sessions.create(
            session_id,
            state=replayed.state,
            pool=replayed.pool,
            artifact=artifact,
        )
        sessions.set_current(
            session_id,
            current_question["id"],
            shown_at=current.shown_at,
        )
        try:
            conn.commit()
        except Exception:
            sessions.discard(session_id)
            raise
        return "live"
    finally:
        if conn.in_transaction:
            conn.rollback()
        conn.close()
