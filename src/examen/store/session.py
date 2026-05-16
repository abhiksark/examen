# src/examen/store/session.py
"""Session and answer CRUD."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class SessionRecord:
    session_id: str
    repo_id: int
    commit_sha: str
    branch: str | None
    mode_kind: str
    mode_params_json: str
    artifact_path: str
    generator_model: str
    codegraph_version: str
    generated_at: str


@dataclass
class AnswerRecord:
    session_id: str
    question_id: str
    topic_id: int
    question_type: str
    difficulty: int
    is_drill: bool
    confidence: int
    correctness: float
    score: float
    miscalibration_delta: float
    shown_at: str
    answered_at: str


def insert_session(conn: sqlite3.Connection, rec: SessionRecord) -> None:
    conn.execute(
        """
        INSERT INTO session(
            session_id, repo_id, commit_sha, branch, mode_kind, mode_params_json,
            artifact_path, generator_model, codegraph_version, generated_at,
            started_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            rec.session_id, rec.repo_id, rec.commit_sha, rec.branch,
            rec.mode_kind, rec.mode_params_json, rec.artifact_path,
            rec.generator_model, rec.codegraph_version, rec.generated_at,
            _now_iso(),
        ),
    )


def insert_answer(conn: sqlite3.Connection, rec: AnswerRecord) -> None:
    conn.execute(
        """
        INSERT INTO answer(
            session_id, question_id, topic_id, question_type, difficulty,
            is_drill, confidence, correctness, score, miscalibration_delta,
            shown_at, answered_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            rec.session_id, rec.question_id, rec.topic_id, rec.question_type,
            rec.difficulty, int(rec.is_drill), rec.confidence, rec.correctness,
            rec.score, rec.miscalibration_delta, rec.shown_at, rec.answered_at,
        ),
    )


def finalize_session(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    total_questions_shown: int,
    overall_score: float,
    overall_calibration: float,
) -> None:
    conn.execute(
        """
        UPDATE session SET
            completed_at = ?,
            total_questions_shown = ?,
            overall_score = ?,
            overall_calibration = ?
        WHERE session_id = ?
        """,
        (_now_iso(), total_questions_shown, overall_score, overall_calibration, session_id),
    )
    conn.execute(
        "UPDATE repo SET last_session_at = ? "
        "WHERE repo_id = (SELECT repo_id FROM session WHERE session_id = ?)",
        (_now_iso(), session_id),
    )


def list_sessions_for_repo(
    conn: sqlite3.Connection,
    *,
    repo_id: int,
) -> list[dict[str, Any]]:
    cur = conn.execute(
        "SELECT * FROM session WHERE repo_id = ? ORDER BY started_at DESC",
        (repo_id,),
    )
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row, strict=False)) for row in cur.fetchall()]


def load_in_progress_session(
    conn: sqlite3.Connection,
    *,
    session_id: str,
) -> dict[str, Any] | None:
    cur = conn.execute(
        "SELECT * FROM session WHERE session_id = ? AND completed_at IS NULL",
        (session_id,),
    )
    row = cur.fetchone()
    if row is None:
        return None
    cols = [d[0] for d in cur.description]
    return dict(zip(cols, row, strict=False))
