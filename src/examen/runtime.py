# src/examen/runtime.py
"""Pure quiz-runtime helpers shared by live execution and restart replay."""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from examen.adaptive.loop import (
    NoMoreQuestionsError,
    QuestionPool,
    SessionState,
    init_session_state,
    is_session_complete,
    on_correct,
    on_wrong,
    select_next_question,
)
from examen.adaptive.scoring import brier_score, jaccard_similarity, miscalibration_delta
from examen.artifact.types import Artifact, Question


class ReplayAnswer(Protocol):
    """Persisted answer fields required to rebuild adaptive state."""

    question_id: str
    question_type: str
    difficulty: int
    is_drill: bool
    confidence: int
    correctness: float
    score: float
    miscalibration_delta: float
    selected_choices: list[str] | None
    answer_sequence: int | None


class SessionReplayError(ValueError):
    """Persisted answers cannot be reconciled with their artifact."""


@dataclass(frozen=True)
class ReplayedSession:
    """Adaptive state reconstructed from an immutable artifact and answers."""

    state: SessionState
    pool: QuestionPool
    current_question: Question | None


def _finite_close(actual: float, persisted: float) -> bool:
    """Compare a derived value with a finite numeric value loaded from SQLite."""
    try:
        persisted_float = float(persisted)
    except (TypeError, ValueError):
        return False
    return math.isfinite(persisted_float) and math.isclose(
        actual,
        persisted_float,
        abs_tol=1e-12,
    )


def serialize_artifact_snapshot(artifact: Artifact) -> str:
    """Serialize a validated artifact canonically for immutable persistence."""
    return json.dumps(
        artifact,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def question_pool_from_artifact(artifact: Artifact) -> QuestionPool:
    """Build the adaptive question pools for one artifact."""
    drill_map: dict[str, list[Question]] = {topic["id"]: [] for topic in artifact["topics"]}
    for topic_id, questions in artifact["drill_questions"].items():
        drill_map.setdefault(topic_id, []).extend(questions)
    return QuestionPool(baseline=artifact["questions"], drill_by_topic=drill_map)


def questions_by_id(artifact: Artifact) -> dict[str, Question]:
    """Index every baseline and drill question by its validated unique ID."""
    questions = {question["id"]: question for question in artifact["questions"]}
    for drill_questions in artifact["drill_questions"].values():
        questions.update({question["id"]: question for question in drill_questions})
    return questions


def find_question(artifact: Artifact, question_id: str) -> Question | None:
    """Return one question from either pool, or ``None`` when absent."""
    return questions_by_id(artifact).get(question_id)


def selected_choices_are_valid(question: Question, choices: list[str]) -> bool:
    """Return whether submitted choices belong to the rendered question."""
    if not choices or len(choices) != len(set(choices)):
        return False
    if question["type"] == "mc":
        option_ids = {option["id"] for option in question["answer"]["options"]}
        return len(choices) == 1 and choices[0] in option_ids
    if question["type"] == "blast_radius":
        candidates = set(question["answer"]["candidates"])
        return set(choices) <= candidates
    return False


def grade_question(question: Question, choices: list[str]) -> float:
    """Return raw correctness in ``[0, 1]`` for one submitted answer."""
    if question["type"] == "mc":
        if len(choices) != 1:
            return 0.0
        return 1.0 if choices[0] == question["answer"]["correct"] else 0.0
    if question["type"] == "blast_radius":
        user_set = set(choices)
        correct_set = set(question["answer"]["correct_set"])
        if question["answer"].get("scoring") == "exact":
            return 1.0 if user_set == correct_set else 0.0
        return jaccard_similarity(user_set, correct_set)
    return 0.0


def select_and_mark_next(
    state: SessionState,
    pool: QuestionPool,
) -> Question | None:
    """Select the next question and record that it has been shown."""
    if is_session_complete(state):
        return None
    try:
        question = select_next_question(state, pool)
    except NoMoreQuestionsError:
        return None
    state.asked_question_ids.add(question["id"])
    state.topics[question["topic_id"]].questions_asked += 1
    return question


def apply_answer_to_state(
    state: SessionState,
    question: Question,
    *,
    correctness: float,
    miscalibration: float,
) -> None:
    """Apply one graded answer to the adaptive state in place."""
    weight = float(question.get("weight", 1.0))
    topic_state = state.topics[question["topic_id"]]
    topic_state.miscalib += weight * miscalibration
    state.questions_answered += 1
    state.budget_remaining -= 1
    if correctness >= 0.5:
        on_correct(state, topic_id=question["topic_id"])
    else:
        on_wrong(state, topic_id=question["topic_id"])


def replay_session(
    artifact: Artifact,
    answers: Sequence[ReplayAnswer],
) -> ReplayedSession:
    """Deterministically rebuild an unfinished session from persisted answers.

    Every saved answer must match the question the adaptive loop would have
    rendered at that point. A mismatch indicates a tampered snapshot/history
    row or a sequencing contract the current runner cannot safely resume.
    """
    state = init_session_state(
        topic_ids=[topic["id"] for topic in artifact["topics"]],
        question_budget=len(artifact["questions"]),
    )
    pool = question_pool_from_artifact(artifact)

    for expected_sequence, answer in enumerate(answers, start=1):
        if answer.answer_sequence != expected_sequence:
            raise SessionReplayError(
                "persisted answer sequence is not contiguous: "
                f"expected {expected_sequence}, got {answer.answer_sequence!r}"
            )
        expected = select_and_mark_next(state, pool)
        if expected is None:
            raise SessionReplayError(
                f"answer {answer.question_id!r} appears after the quiz was complete"
            )
        if expected["id"] != answer.question_id:
            raise SessionReplayError(
                "persisted answer sequence does not match the adaptive runner: "
                f"expected {expected['id']!r}, got {answer.question_id!r}"
            )
        if (
            answer.question_type != expected["type"]
            or answer.difficulty != expected["difficulty"]
            or answer.is_drill != bool(expected.get("is_drill", False))
        ):
            raise SessionReplayError(
                f"persisted metadata for answer {answer.question_id!r} "
                "does not match its artifact question"
            )
        if answer.selected_choices is None or not selected_choices_are_valid(
            expected,
            answer.selected_choices,
        ):
            raise SessionReplayError(
                f"persisted selections for answer {answer.question_id!r} are invalid"
            )
        replayed_correctness = grade_question(expected, answer.selected_choices)
        if not _finite_close(replayed_correctness, answer.correctness):
            raise SessionReplayError(
                f"persisted correctness for answer {answer.question_id!r} "
                "does not match its selected choices"
            )
        try:
            replayed_score = brier_score(
                correctness=answer.correctness,
                confidence=answer.confidence,
            )
            replayed_bias = miscalibration_delta(
                correctness=answer.correctness,
                confidence=answer.confidence,
            )
        except (TypeError, ValueError) as error:
            raise SessionReplayError(
                f"persisted grading values for answer {answer.question_id!r} are invalid"
            ) from error
        if not _finite_close(replayed_score, answer.score):
            raise SessionReplayError(
                f"persisted score for answer {answer.question_id!r} is inconsistent"
            )
        if not _finite_close(replayed_bias, answer.miscalibration_delta):
            raise SessionReplayError(
                f"persisted calibration for answer {answer.question_id!r} is inconsistent"
            )
        apply_answer_to_state(
            state,
            expected,
            correctness=answer.correctness,
            miscalibration=answer.miscalibration_delta,
        )

    return ReplayedSession(
        state=state,
        pool=pool,
        current_question=select_and_mark_next(state, pool),
    )
