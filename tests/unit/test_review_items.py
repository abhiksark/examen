# tests/unit/test_review_items.py
"""Tests for the retention-review view-model (results screen)."""

from __future__ import annotations

from examen.artifact.types import Artifact
from examen.viewmodel import review_items, review_quadrant


def _artifact() -> Artifact:
    return {
        "schema_version": 1,
        "quiz_id": "test-review",
        "generated_at": "2026-06-30T00:00:00Z",
        "generator": {
            "model": "test", "codegraph_version": "test", "skill_version": "test"
        },
        "repo": {"root": "/test", "commit": "test", "dirty": False},
        "mode": {"kind": "diff", "params": {}},
        "topics": [{"id": "auth", "label": "Authentication", "files": []}],
        "questions": [
            {
                "id": "q_mc", "topic_id": "auth", "type": "mc", "difficulty": 2,
                "weight": 1.0, "is_drill": False,
                "context": {"files": [{"path": "a.py", "lines": "1-9"}]},
                "prompt": "What raises on expiry?",
                "answer": {
                    "options": [
                        {"id": "a", "text": "Nothing is raised"},
                        {"id": "b", "text": "TokenExpiredError"},
                    ],
                    "correct": "b", "explanation": "see line 19",
                },
                "verification": {"source": "codegraph"},
            },
            {
                "id": "q_blast", "topic_id": "auth", "type": "blast_radius",
                "difficulty": 3, "weight": 1.0, "is_drill": False,
                "context": {"files": [{"path": "a.py", "lines": "1-40"}]},
                "prompt": "What breaks if user_id changes?",
                "answer": {
                    "candidates": ["a.py", "b.py", "c.py"],
                    "correct_set": ["a.py", "b.py"], "scoring": "jaccard",
                },
                "verification": {"source": "codegraph"},
            },
        ],
        "drill_questions": {},
    }  # type: ignore[return-value]


def test_quadrant_classification() -> None:
    # Confidence >= 4 is "confident"; imperfect set answers remain reviewable.
    assert review_quadrant(correctness=0.0, confidence=5) == "confident_wrong"
    assert review_quadrant(correctness=0.0, confidence=2) == "unsure_wrong"
    assert review_quadrant(correctness=1.0, confidence=2) == "got_lucky"
    assert review_quadrant(correctness=1.0, confidence=5) == "confident_correct"
    assert review_quadrant(correctness=0.0, confidence=4) == "confident_wrong"
    assert review_quadrant(correctness=0.0, confidence=3) == "unsure_wrong"
    assert review_quadrant(correctness=0.5, confidence=5) == "partial"
    assert review_quadrant(correctness=0.5, confidence=1) == "partial"


def test_confident_correct_is_omitted() -> None:
    answers = [{"question_id": "q_mc", "confidence": 5, "correctness": 1.0}]
    assert review_items(answers, _artifact()) == []


def test_confident_wrong_sorts_first() -> None:
    answers = [
        {"question_id": "q_blast", "confidence": 2, "correctness": 1.0},  # got_lucky
        {"question_id": "q_mc", "confidence": 5, "correctness": 0.0},     # confident_wrong
    ]
    items = review_items(answers, _artifact())
    assert [it["quadrant"] for it in items] == ["confident_wrong", "got_lucky"]


def test_three_way_quadrant_order() -> None:
    answers = [
        {"question_id": "q_blast", "confidence": 2, "correctness": 1.0},  # got_lucky
        {"question_id": "q_mc", "confidence": 5, "correctness": 0.0},     # confident_wrong
        {"question_id": "q_blast", "confidence": 2, "correctness": 0.0},  # unsure_wrong
    ]
    items = review_items(answers, _artifact())
    assert [it["quadrant"] for it in items] == [
        "confident_wrong", "unsure_wrong", "got_lucky",
    ]


def test_mc_feedback_carries_correct_text_and_explanation() -> None:
    answers = [{
        "question_id": "q_mc",
        "confidence": 5,
        "correctness": 0.0,
        "selected_choices": ["a"],
    }]
    item = review_items(answers, _artifact())[0]
    assert item["kind"] == "mc"
    assert item["correct_text"] == "TokenExpiredError"
    assert item["explanation"] == "see line 19"
    assert item["selected_texts"] == ["Nothing is raised"]
    assert item["topic"] == "Authentication"
    assert item["files"] == [{"path": "a.py", "lines": "1-9"}]


def test_blast_radius_feedback_carries_correct_set_and_score() -> None:
    answers = [{
        "question_id": "q_blast",
        "confidence": 5,
        # review_items consumes persisted correctness; it does not grade choices.
        "correctness": 0.5,
        "selected_choices": ["a.py", "c.py"],
    }]
    item = review_items(answers, _artifact())[0]
    assert item["quadrant"] == "partial"
    assert item["tag"] == "Partially right"
    assert item["kind"] == "blast_radius"
    assert item["correct_set"] == ["a.py", "b.py"]
    assert item["selected_set"] == ["a.py", "c.py"]
    assert item["missed_set"] == ["b.py"]
    assert item["extra_set"] == ["c.py"]
    assert item["score_pct"] == 50


def test_legacy_answer_without_selected_choices_remains_reviewable() -> None:
    answers = [
        {"question_id": "q_mc", "confidence": 5, "correctness": 0.0},
        {"question_id": "q_blast", "confidence": 2, "correctness": 1.0},
    ]
    items = review_items(answers, _artifact())

    assert items[0]["selected_texts"] is None
    assert items[1]["selected_set"] is None
    assert items[1]["missed_set"] is None
    assert items[1]["extra_set"] is None


def test_missing_question_is_skipped() -> None:
    # An answer whose question_id is no longer in the artifact is dropped, not raised.
    answers = [{"question_id": "ghost", "confidence": 5, "correctness": 0.0}]
    assert review_items(answers, _artifact()) == []
