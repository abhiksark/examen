# tests/unit/test_weighted_average.py
"""Tests for results.weighted_row_average — importance-weighted aggregation.

The runner weights each answer's score (and calibration) by its question's
`weight`, so a wrong answer on a high-importance question costs more than a
peripheral one. These pin that the weighting actually bites, the
missing-question default, and the empty-rows guard.
"""

from __future__ import annotations

from examen.artifact.types import Question
from examen.results import weighted_row_average as _weighted_average


def _q(qid: str, weight: float) -> Question:
    return {
        "id": qid, "topic_id": "t", "type": "mc", "difficulty": 1,
        "weight": weight, "is_drill": False,
        "context": {"files": []}, "prompt": "?",
        "answer": {"options": [], "correct": "a"},
        "verification": {"source": "llm_projected"},
    }


def test_weight_shifts_the_average_proportionally() -> None:
    # rows: (question_id, topic_id, score, miscalibration_delta); index 2 = score.
    # A heavily-weighted 0.0 must drag the mean below the unweighted 0.5.
    questions = {"q_heavy": _q("q_heavy", 3.0), "q_light": _q("q_light", 1.0)}
    rows = [("q_heavy", 0, 0.0, 0.0), ("q_light", 0, 1.0, 0.0)]
    # (3*0 + 1*1) / (3 + 1) = 0.25, not the unweighted 0.5
    assert _weighted_average(rows, questions, 2) == 0.25


def test_missing_question_defaults_to_weight_one() -> None:
    rows = [("ghost", 0, 1.0, 0.0), ("ghost2", 0, 0.0, 0.0)]
    assert _weighted_average(rows, {}, 2) == 0.5


def test_empty_rows_return_zero() -> None:
    assert _weighted_average([], {}, 2) == 0.0
