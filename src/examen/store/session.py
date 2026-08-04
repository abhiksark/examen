# src/examen/store/session.py
"""Session and answer CRUD."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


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
    artifact_json: str | None = None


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
    selected_choices: list[str] | None = None
    answer_sequence: int | None = None


@dataclass(frozen=True)
class CurrentQuestionRecord:
    """Persisted question currently shown to an unfinished session."""

    question_id: str
    shown_at: str


@dataclass(frozen=True)
class TopicSessionRecord:
    """Final aggregate for one stable topic in a completed session."""

    session_id: str
    topic_id: int
    questions_count: int
    topic_score: float
    topic_calibration: float
    floor_difficulty: int | None
    cluster_files: list[str]
    topic_accuracy: float | None = None


def insert_session(conn: sqlite3.Connection, rec: SessionRecord) -> None:
    conn.execute(
        """
        INSERT INTO session(
            session_id, repo_id, commit_sha, branch, mode_kind, mode_params_json,
            artifact_path, generator_model, codegraph_version, generated_at,
            started_at, artifact_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            rec.session_id, rec.repo_id, rec.commit_sha, rec.branch,
            rec.mode_kind, rec.mode_params_json, rec.artifact_path,
            rec.generator_model, rec.codegraph_version, rec.generated_at,
            _now_iso(), rec.artifact_json,
        ),
    )


def insert_answer(conn: sqlite3.Connection, rec: AnswerRecord) -> None:
    answer_sequence = rec.answer_sequence
    if answer_sequence is None:
        answer_sequence = conn.execute(
            "SELECT COALESCE(MAX(answer_sequence), 0) + 1 "
            "FROM answer WHERE session_id = ?",
            (rec.session_id,),
        ).fetchone()[0]
    conn.execute(
        """
        INSERT INTO answer(
            session_id, question_id, topic_id, question_type, difficulty,
            is_drill, confidence, correctness, score, miscalibration_delta,
            shown_at, answered_at, selected_choices_json, answer_sequence
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            rec.session_id, rec.question_id, rec.topic_id, rec.question_type,
            rec.difficulty, int(rec.is_drill), rec.confidence, rec.correctness,
            rec.score, rec.miscalibration_delta, rec.shown_at, rec.answered_at,
            json.dumps(rec.selected_choices) if rec.selected_choices is not None else None,
            answer_sequence,
        ),
    )


def get_session_artifact_json(
    conn: sqlite3.Connection, *, session_id: str
) -> str | None:
    """Return the immutable artifact snapshot saved for a session, if available."""
    row = conn.execute(
        "SELECT artifact_json FROM session WHERE session_id = ?",
        (session_id,),
    ).fetchone()
    return row[0] if row is not None else None


def latest_resumable_session(
    conn: sqlite3.Connection,
    *,
    artifact_json: str,
) -> str | None:
    """Return the newest unfinished session for an exact artifact snapshot."""
    row = conn.execute(
        "SELECT session_id FROM session "
        "WHERE completed_at IS NULL "
        "AND current_question_id IS NOT NULL "
        "AND artifact_json = ? "
        "ORDER BY started_at DESC LIMIT 1",
        (artifact_json,),
    ).fetchone()
    return row[0] if row is not None else None


def get_current_question(
    conn: sqlite3.Connection, *, session_id: str
) -> CurrentQuestionRecord | None:
    """Return the unfinished session's persisted current question, if any."""
    row = conn.execute(
        "SELECT current_question_id, current_question_shown_at "
        "FROM session WHERE session_id = ? AND completed_at IS NULL",
        (session_id,),
    ).fetchone()
    if row is None or row[0] is None or row[1] is None:
        return None
    return CurrentQuestionRecord(question_id=row[0], shown_at=row[1])


def set_current_question(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    question_id: str,
    shown_at: str | None = None,
) -> CurrentQuestionRecord | None:
    """Persist the question being shown and return its effective display time.

    Re-rendering the same question preserves the original timestamp. Moving to
    another question records a new timestamp. Missing or completed sessions are
    left untouched and return ``None``.
    """
    effective_shown_at = shown_at or _now_iso()
    conn.execute(
        """
        UPDATE session SET
            current_question_shown_at = CASE
                WHEN current_question_id = ? AND current_question_shown_at IS NOT NULL
                THEN current_question_shown_at
                ELSE ?
            END,
            current_question_id = ?
        WHERE session_id = ? AND completed_at IS NULL
        """,
        (question_id, effective_shown_at, question_id, session_id),
    )
    return get_current_question(conn, session_id=session_id)


def clear_current_question(conn: sqlite3.Connection, *, session_id: str) -> None:
    """Clear persisted display state for an unfinished session."""
    conn.execute(
        "UPDATE session SET current_question_id = NULL, "
        "current_question_shown_at = NULL "
        "WHERE session_id = ? AND completed_at IS NULL",
        (session_id,),
    )


def list_answers(conn: sqlite3.Connection, *, session_id: str) -> list[AnswerRecord]:
    """Return a session's answers in response order, including saved selections."""
    rows = conn.execute(
        """
        SELECT session_id, question_id, topic_id, question_type, difficulty,
               is_drill, confidence, correctness, score, miscalibration_delta,
               shown_at, answered_at, selected_choices_json, answer_sequence
        FROM answer
        WHERE session_id = ?
        ORDER BY answer_sequence
        """,
        (session_id,),
    ).fetchall()
    answers: list[AnswerRecord] = []
    for row in rows:
        selected_choices: list[str] | None = None
        if row[12] is not None:
            try:
                decoded = json.loads(row[12])
            except (json.JSONDecodeError, TypeError):
                decoded = None
            if isinstance(decoded, list) and all(isinstance(choice, str) for choice in decoded):
                selected_choices = decoded
        answers.append(
            AnswerRecord(
                session_id=row[0],
                question_id=row[1],
                topic_id=row[2],
                question_type=row[3],
                difficulty=row[4],
                is_drill=bool(row[5]),
                confidence=row[6],
                correctness=row[7],
                score=row[8],
                miscalibration_delta=row[9],
                shown_at=row[10],
                answered_at=row[11],
                selected_choices=selected_choices,
                answer_sequence=row[13],
            )
        )
    return answers


def insert_topic_session(conn: sqlite3.Connection, rec: TopicSessionRecord) -> None:
    """Upsert a topic aggregate so crash recovery repairs partial finalization."""
    conn.execute(
        """
        INSERT INTO topic_session(
            session_id, topic_id, questions_count, topic_score,
            topic_calibration, floor_difficulty, cluster_file_set_json,
            topic_accuracy
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(session_id, topic_id) DO UPDATE SET
            questions_count = excluded.questions_count,
            topic_score = excluded.topic_score,
            topic_calibration = excluded.topic_calibration,
            floor_difficulty = excluded.floor_difficulty,
            cluster_file_set_json = excluded.cluster_file_set_json,
            topic_accuracy = excluded.topic_accuracy
        """,
        (
            rec.session_id,
            rec.topic_id,
            rec.questions_count,
            rec.topic_score,
            rec.topic_calibration,
            rec.floor_difficulty,
            json.dumps(rec.cluster_files),
            rec.topic_accuracy,
        ),
    )


def finalize_session(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    total_questions_shown: int,
    overall_score: float,
    overall_calibration: float,
    overall_accuracy: float | None = None,
) -> None:
    completed_at = _now_iso()
    updated = conn.execute(
        """
        UPDATE session SET
            completed_at = ?,
            total_questions_shown = ?,
            overall_score = ?,
            overall_calibration = ?,
            overall_accuracy = ?,
            current_question_id = NULL,
            current_question_shown_at = NULL
        WHERE session_id = ? AND completed_at IS NULL
        """,
        (
            completed_at,
            total_questions_shown,
            overall_score,
            overall_calibration,
            overall_accuracy,
            session_id,
        ),
    )
    if updated.rowcount == 0:
        return
    conn.execute(
        "UPDATE repo SET last_session_at = ? "
        "WHERE repo_id = (SELECT repo_id FROM session WHERE session_id = ?)",
        (completed_at, session_id),
    )
