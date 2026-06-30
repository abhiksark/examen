# tests/unit/test_grading.py
"""Tests for answer grading behavior."""

from __future__ import annotations

from examen.artifact.types import Question
from examen.serve import _grade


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
