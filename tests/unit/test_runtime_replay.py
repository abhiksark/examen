# tests/unit/test_runtime_replay.py
"""Tests for deterministic reconstruction of persisted adaptive sessions."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from examen.adaptive.scoring import brier_score, miscalibration_delta
from examen.artifact.loader import load_artifact
from examen.artifact.types import Artifact, Question
from examen.runtime import (
    ReplayAnswer,
    SessionReplayError,
    find_question,
    grade_question,
    replay_session,
    serialize_artifact_snapshot,
)
from examen.store.session import AnswerRecord

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def _artifact() -> Artifact:
    """Load a fresh validated artifact for each test."""
    return load_artifact(FIXTURE)


def _question(artifact: Artifact, question_id: str) -> Question:
    question = find_question(artifact, question_id)
    assert question is not None
    return question


def _answer(
    artifact: Artifact,
    question_id: str,
    *,
    sequence: int,
    choices: list[str],
    confidence: int = 5,
) -> AnswerRecord:
    """Build a self-consistent persisted answer for replay."""
    question = _question(artifact, question_id)
    correctness = grade_question(question, choices)
    return AnswerRecord(
        session_id="session-1",
        question_id=question_id,
        topic_id=1,
        question_type=question["type"],
        difficulty=question["difficulty"],
        is_drill=bool(question.get("is_drill", False)),
        confidence=confidence,
        correctness=correctness,
        score=brier_score(correctness=correctness, confidence=confidence),
        miscalibration_delta=miscalibration_delta(
            correctness=correctness,
            confidence=confidence,
        ),
        shown_at="2026-08-04T10:00:00+00:00",
        answered_at="2026-08-04T10:00:01+00:00",
        selected_choices=choices,
        answer_sequence=sequence,
    )


def test_replay_restores_baseline_progress_and_selects_next_question() -> None:
    artifact = _artifact()

    replayed = replay_session(
        artifact,
        [_answer(artifact, "q4", sequence=1, choices=["a"])],
    )

    assert replayed.current_question is not None
    assert replayed.current_question["id"] == "q1"
    assert replayed.state.questions_answered == 1
    assert replayed.state.budget_remaining == 4
    assert replayed.state.asked_question_ids == {"q4", "q1"}
    assert replayed.state.topics["api"].floor_difficulty == 2
    assert replayed.state.topics["api"].level == 3
    assert replayed.state.topics["auth"].questions_asked == 1


def test_replay_wrong_baseline_answer_selects_the_expected_drill() -> None:
    artifact = _artifact()

    replayed = replay_session(
        artifact,
        [_answer(artifact, "q4", sequence=1, choices=["b"])],
    )

    assert replayed.current_question is not None
    assert replayed.current_question["id"] == "d_api_1"
    api_state = replayed.state.topics["api"]
    assert api_state.drilling is True
    assert api_state.drill_budget == 2
    assert api_state.drill_ceiling == 2
    assert api_state.level == 1
    assert api_state.questions_asked == 2
    assert replayed.state.asked_question_ids == {"q4", "d_api_1"}


def test_replay_rejects_answer_sequence_gap() -> None:
    artifact = _artifact()
    answer = _answer(artifact, "q4", sequence=2, choices=["a"])

    with pytest.raises(SessionReplayError, match="not contiguous"):
        replay_session(artifact, [answer])


def test_replay_rejects_answer_outside_adaptive_order() -> None:
    artifact = _artifact()
    answer = _answer(artifact, "q1", sequence=1, choices=["b"])

    with pytest.raises(SessionReplayError, match="adaptive runner"):
        replay_session(artifact, [answer])


def test_replay_rejects_correctness_that_disagrees_with_selected_choices() -> None:
    artifact = _artifact()
    answer = _answer(artifact, "q4", sequence=1, choices=["a"])
    tampered = replace(
        answer,
        correctness=0.0,
        score=brier_score(correctness=0.0, confidence=answer.confidence),
        miscalibration_delta=miscalibration_delta(
            correctness=0.0,
            confidence=answer.confidence,
        ),
    )

    with pytest.raises(SessionReplayError, match="selected choices"):
        replay_session(artifact, [tampered])


@pytest.mark.parametrize(
    "selected_choices",
    [None, [], ["not-an-option"], ["a", "a"]],
)
def test_replay_rejects_missing_or_invalid_selected_choices(
    selected_choices: list[str] | None,
) -> None:
    artifact = _artifact()
    answer = _answer(artifact, "q4", sequence=1, choices=["a"])
    tampered = replace(answer, selected_choices=selected_choices)

    with pytest.raises(SessionReplayError, match="persisted selections"):
        replay_session(artifact, [tampered])


@pytest.mark.parametrize("confidence", [0, 6])
def test_replay_wraps_invalid_grading_values(confidence: int) -> None:
    artifact = _artifact()
    answer = _answer(artifact, "q4", sequence=1, choices=["a"])
    tampered = replace(answer, confidence=confidence)

    with pytest.raises(SessionReplayError, match="persisted grading values"):
        replay_session(artifact, [tampered])


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("score", 0.25, "persisted score"),
        ("miscalibration_delta", 0.25, "persisted calibration"),
    ],
)
def test_replay_rejects_tampered_score_or_calibration(
    field: str,
    value: float,
    message: str,
) -> None:
    artifact = _artifact()
    answer = _answer(artifact, "q4", sequence=1, choices=["a"])
    tampered = replace(answer, **{field: value})

    with pytest.raises(SessionReplayError, match=message):
        replay_session(artifact, [tampered])


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("question_type", "blast_radius"),
        ("difficulty", 5),
        ("is_drill", True),
    ],
)
def test_replay_rejects_question_metadata_mismatch(
    field: str,
    value: str | int | bool,
) -> None:
    artifact = _artifact()
    answer = _answer(artifact, "q4", sequence=1, choices=["a"])
    mismatched = replace(answer, **{field: value})

    with pytest.raises(SessionReplayError, match="persisted metadata"):
        replay_session(artifact, [mismatched])


def test_replay_returns_no_current_question_when_session_is_complete() -> None:
    artifact = _artifact()
    answers: list[ReplayAnswer] = [
        _answer(artifact, "q4", sequence=1, choices=["a"]),
        _answer(artifact, "q1", sequence=2, choices=["b"]),
        _answer(artifact, "q3", sequence=3, choices=["a"]),
    ]

    replayed = replay_session(artifact, answers)

    assert replayed.current_question is None
    assert replayed.state.questions_answered == 3
    assert replayed.state.budget_remaining == 2
    assert all(
        topic_state.floor_difficulty == 2
        for topic_state in replayed.state.topics.values()
    )


def test_artifact_snapshot_serialization_rejects_non_finite_numbers() -> None:
    artifact = _artifact()
    artifact["questions"][0]["weight"] = float("nan")

    with pytest.raises(ValueError, match="JSON compliant"):
        serialize_artifact_snapshot(artifact)
