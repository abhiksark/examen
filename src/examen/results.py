# src/examen/results.py
"""Quiz grading, final aggregation, and persisted result loading."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from examen.adaptive.loop import SessionState
from examen.artifact.loader import ArtifactLoadError, parse_artifact
from examen.artifact.types import Artifact, Question
from examen.runtime import questions_by_id
from examen.store.session import (
    AnswerRecord,
    TopicSessionRecord,
    finalize_session,
    insert_topic_session,
    list_answers,
)


@dataclass(frozen=True)
class TopicResult:
    """Persisted aggregates and confidence for one stable topic."""

    topic_id: int
    label: str
    accuracy: float
    calibration_score: float
    calibration_bias: float
    floor_difficulty: int | None
    average_confidence: float


@dataclass(frozen=True)
class SessionResult:
    """All database-backed data needed by the result and card routes."""

    session_id: str
    completed: bool
    questions_shown: int
    accuracy: float
    calibration_score: float
    calibration_bias: float
    repo_path: str | None
    topics: list[TopicResult]
    answers: list[AnswerRecord]
    artifact: Artifact | None
    artifact_error: str | None


def weighted_row_average(
    rows: list[tuple[str, int, float, float]],
    artifact_questions: dict[str, Question],
    value_index: int,
) -> float:
    """Compatibility helper for importance-weighted tuple-row aggregation."""
    weighted_total = 0.0
    total_weight = 0.0
    for row in rows:
        question = artifact_questions.get(row[0])
        weight = float(question.get("weight", 1.0)) if question is not None else 1.0
        weighted_total += float(row[value_index]) * weight
        total_weight += weight
    return weighted_total / total_weight if total_weight else 0.0


def _weighted_answer_average(
    answers: list[AnswerRecord],
    artifact_questions: dict[str, Question],
    value: Callable[[AnswerRecord], float],
) -> float:
    weighted_total = 0.0
    total_weight = 0.0
    for answer in answers:
        question = artifact_questions.get(answer.question_id)
        weight = float(question.get("weight", 1.0)) if question is not None else 1.0
        weighted_total += value(answer) * weight
        total_weight += weight
    return weighted_total / total_weight if total_weight else 0.0


def finalize_results(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    artifact: Artifact,
    state: SessionState,
) -> None:
    """Write weighted topic/session aggregates exactly once."""
    row = conn.execute(
        "SELECT completed_at FROM session WHERE session_id = ?",
        (session_id,),
    ).fetchone()
    if row is None or row[0] is not None:
        return

    answers = list_answers(conn, session_id=session_id)
    artifact_questions = questions_by_id(artifact)
    artifact_topics = {topic["id"]: topic for topic in artifact["topics"]}

    overall_accuracy = _weighted_answer_average(
        answers, artifact_questions, lambda answer: answer.correctness,
    )
    overall_calibration_score = _weighted_answer_average(
        answers, artifact_questions, lambda answer: answer.score,
    )
    overall_calibration_bias = _weighted_answer_average(
        answers, artifact_questions, lambda answer: answer.miscalibration_delta,
    )

    grouped: dict[int, list[AnswerRecord]] = {}
    for answer in answers:
        grouped.setdefault(answer.topic_id, []).append(answer)

    for topic_id, topic_answers in grouped.items():
        first_question = artifact_questions.get(topic_answers[0].question_id)
        if first_question is None:
            continue
        artifact_topic = artifact_topics[first_question["topic_id"]]
        floor = state.topics[artifact_topic["id"]].floor_difficulty
        insert_topic_session(
            conn,
            TopicSessionRecord(
                session_id=session_id,
                topic_id=topic_id,
                questions_count=len(topic_answers),
                topic_accuracy=_weighted_answer_average(
                    topic_answers,
                    artifact_questions,
                    lambda answer: answer.correctness,
                ),
                topic_score=_weighted_answer_average(
                    topic_answers,
                    artifact_questions,
                    lambda answer: answer.score,
                ),
                topic_calibration=_weighted_answer_average(
                    topic_answers,
                    artifact_questions,
                    lambda answer: answer.miscalibration_delta,
                ),
                floor_difficulty=floor if floor >= 1 else None,
                cluster_files=artifact_topic["files"],
            ),
        )

    finalize_session(
        conn,
        session_id=session_id,
        total_questions_shown=len(answers),
        overall_accuracy=overall_accuracy,
        overall_score=overall_calibration_score,
        overall_calibration=overall_calibration_bias,
    )


def load_session_artifact(
    conn: sqlite3.Connection,
    *,
    session_id: str,
) -> tuple[Artifact | None, str | None]:
    """Load a session's immutable snapshot without trusting a mutable path."""
    row = conn.execute(
        "SELECT artifact_json, commit_sha, mode_kind, generated_at, "
        "generator_model, codegraph_version "
        "FROM session WHERE session_id = ?",
        (session_id,),
    ).fetchone()
    if row is None:
        return None, "session not found"
    snapshot = row[0]
    if snapshot is None:
        return None, "this legacy session predates immutable artifact snapshots"
    try:
        artifact = parse_artifact(snapshot, source=f"session {session_id!r} snapshot")
    except ArtifactLoadError as error:
        return None, str(error)
    if (
        artifact["repo"]["commit"] != row[1]
        or artifact["mode"]["kind"] != row[2]
        or artifact["generated_at"] != row[3]
        or artifact["generator"]["model"] != row[4]
        or artifact["generator"]["codegraph_version"] != row[5]
        or not session_id.startswith(f"{artifact['quiz_id']}-")
    ):
        return None, "stored artifact no longer matches the session provenance"
    return artifact, None


def _fallback_average(
    answers: list[AnswerRecord],
    value: Callable[[AnswerRecord], float],
) -> float:
    if not answers:
        return 0.0
    return sum(value(answer) for answer in answers) / len(answers)


def load_session_result(
    conn: sqlite3.Connection,
    *,
    session_id: str,
) -> SessionResult | None:
    """Load one session and derive safe legacy fallbacks for new aggregates."""
    row = conn.execute(
        """
        SELECT s.completed_at, s.total_questions_shown, s.overall_accuracy,
               s.overall_score, s.overall_calibration, r.canonical_path
        FROM session s
        JOIN repo r USING(repo_id)
        WHERE s.session_id = ?
        """,
        (session_id,),
    ).fetchone()
    if row is None:
        return None

    answers = list_answers(conn, session_id=session_id)
    artifact, artifact_error = load_session_artifact(conn, session_id=session_id)
    artifact_questions = questions_by_id(artifact) if artifact is not None else {}
    artifact_topic_labels = (
        {topic["id"]: topic["label"] for topic in artifact["topics"]}
        if artifact is not None
        else {}
    )

    accuracy = row[2]
    if accuracy is None:
        accuracy = (
            _weighted_answer_average(
                answers, artifact_questions, lambda answer: answer.correctness,
            )
            if artifact_questions
            else _fallback_average(answers, lambda answer: answer.correctness)
        )
    calibration_score = row[3]
    if calibration_score is None:
        calibration_score = _fallback_average(answers, lambda answer: answer.score)
    calibration_bias = row[4]
    if calibration_bias is None:
        calibration_bias = _fallback_average(
            answers, lambda answer: answer.miscalibration_delta,
        )

    topic_rows = conn.execute(
        """
        SELECT ts.topic_id, t.current_label, ts.topic_accuracy, ts.topic_score,
               ts.topic_calibration, ts.floor_difficulty,
               (SELECT AVG(a.confidence) FROM answer a
                WHERE a.session_id = ts.session_id
                  AND a.topic_id = ts.topic_id) AS avg_confidence
        FROM topic_session ts
        JOIN topic t USING(topic_id)
        WHERE ts.session_id = ?
        ORDER BY t.current_label
        """,
        (session_id,),
    ).fetchall()
    answers_by_topic: dict[int, list[AnswerRecord]] = {}
    for answer in answers:
        answers_by_topic.setdefault(answer.topic_id, []).append(answer)

    topics: list[TopicResult] = []
    for topic_row in topic_rows:
        topic_answers = answers_by_topic.get(topic_row[0], [])
        historical_label = topic_row[1]
        for answer in topic_answers:
            question = artifact_questions.get(answer.question_id)
            if question is not None:
                historical_label = artifact_topic_labels.get(
                    question["topic_id"],
                    historical_label,
                )
                break
        topic_accuracy = topic_row[2]
        if topic_accuracy is None:
            topic_accuracy = (
                _weighted_answer_average(
                    topic_answers,
                    artifact_questions,
                    lambda answer: answer.correctness,
                )
                if artifact_questions
                else _fallback_average(topic_answers, lambda answer: answer.correctness)
            )
        topics.append(
            TopicResult(
                topic_id=topic_row[0],
                label=historical_label,
                accuracy=float(topic_accuracy),
                calibration_score=float(topic_row[3]),
                calibration_bias=float(topic_row[4]),
                floor_difficulty=topic_row[5],
                average_confidence=float(topic_row[6] or 3.0),
            )
        )

    return SessionResult(
        session_id=session_id,
        completed=row[0] is not None,
        questions_shown=int(row[1] if row[1] is not None else len(answers)),
        accuracy=float(accuracy),
        calibration_score=float(calibration_score),
        calibration_bias=float(calibration_bias),
        repo_path=row[5],
        topics=topics,
        answers=answers,
        artifact=artifact,
        artifact_error=artifact_error,
    )
