# tests/unit/test_weighted_average.py
"""Tests for production importance-weighted answer aggregation.

The runner weights each answer's score (and calibration) by its question's
`weight`, so a wrong answer on a high-importance question costs more than a
peripheral one. These pin that the weighting actually bites, the
missing-question default, and the empty-rows guard.
"""

from __future__ import annotations

from examen.artifact.types import Question
from examen.results import _weighted_answer_average
from examen.store.session import AnswerRecord


def _q(qid: str, weight: float) -> Question:
    return {
        "id": qid, "topic_id": "t", "type": "mc", "difficulty": 1,
        "weight": weight, "is_drill": False,
        "context": {"files": []}, "prompt": "?",
        "answer": {"options": [], "correct": "a"},
        "verification": {"source": "llm_projected"},
    }


def _answer(qid: str, value: float) -> AnswerRecord:
    return AnswerRecord(
        session_id="s1",
        question_id=qid,
        topic_id=1,
        question_type="mc",
        difficulty=1,
        is_drill=False,
        confidence=3,
        correctness=value,
        score=value,
        miscalibration_delta=0.0,
        shown_at="2026-08-04T10:00:00Z",
        answered_at="2026-08-04T10:00:01Z",
    )


def test_weight_shifts_the_average_proportionally() -> None:
    # A heavily-weighted 0.0 must drag the mean below the unweighted 0.5.
    questions = {"q_heavy": _q("q_heavy", 3.0), "q_light": _q("q_light", 1.0)}
    answers = [_answer("q_heavy", 0.0), _answer("q_light", 1.0)]
    # (3*0 + 1*1) / (3 + 1) = 0.25, not the unweighted 0.5
    assert _weighted_answer_average(answers, questions, lambda answer: answer.score) == 0.25


def test_missing_question_defaults_to_weight_one() -> None:
    answers = [_answer("ghost", 1.0), _answer("ghost2", 0.0)]
    assert _weighted_answer_average(answers, {}, lambda answer: answer.score) == 0.5


def test_empty_rows_return_zero() -> None:
    assert _weighted_answer_average([], {}, lambda answer: answer.score) == 0.0
