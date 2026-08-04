# tests/unit/test_grading.py
"""Tests for answer grading behavior."""

from __future__ import annotations

from examen.artifact.types import Question
from examen.runtime import grade_question as _grade
from examen.runtime import selected_choices_are_valid


def test_blast_radius_jaccard_awards_partial_credit() -> None:
    question: Question = {
        "id": "q_jaccard",
        "topic_id": "api",
        "type": "blast_radius",
        "difficulty": 3,
        "weight": 1.0,
        "is_drill": False,
        "context": {"files": []},
        "prompt": "Which files are affected?",
        "answer": {
            "candidates": ["src/api/users.py", "src/api/serializers.py"],
            "correct_set": ["src/api/users.py", "src/api/serializers.py"],
            "scoring": "jaccard",
        },
        "verification": {"source": "llm_projected"},
    }

    assert _grade(question, ["src/api/users.py"]) == 0.5
    assert _grade(
        question, ["src/api/serializers.py", "src/api/users.py"],
    ) == 1.0


def test_blast_radius_exact_requires_identical_sets() -> None:
    question: Question = {
        "id": "q_exact",
        "topic_id": "api",
        "type": "blast_radius",
        "difficulty": 3,
        "weight": 1.0,
        "is_drill": False,
        "context": {"files": []},
        "prompt": "Which files are affected?",
        "answer": {
            "candidates": ["src/api/users.py", "src/api/serializers.py"],
            "correct_set": ["src/api/users.py", "src/api/serializers.py"],
            "scoring": "exact",
        },
        "verification": {"source": "llm_projected"},
    }

    assert _grade(question, ["src/api/users.py"]) == 0.0
    assert _grade(
        question, ["src/api/serializers.py", "src/api/users.py"],
    ) == 1.0


def test_selected_choices_must_be_unique_and_declared() -> None:
    question: Question = {
        "id": "q_choices",
        "topic_id": "api",
        "type": "mc",
        "difficulty": 2,
        "weight": 1.0,
        "is_drill": False,
        "context": {"files": []},
        "prompt": "Which option?",
        "answer": {
            "options": [
                {"id": "a", "text": "A"},
                {"id": "b", "text": "B"},
                {"id": "c", "text": "C"},
                {"id": "d", "text": "D"},
            ],
            "correct": "a",
        },
        "verification": {"source": "llm_projected"},
    }

    assert selected_choices_are_valid(question, ["a"])
    assert not selected_choices_are_valid(question, [])
    assert not selected_choices_are_valid(question, ["a", "b"])
    assert not selected_choices_are_valid(question, ["unknown"])
