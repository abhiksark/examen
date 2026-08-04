# tests/unit/test_score_grade.py
"""Tests for the share-card grade helpers."""

from __future__ import annotations

import pytest

from examen.viewmodel import accuracy_to_grade, grade_caption, score_to_grade, strip_path


@pytest.mark.parametrize(
    "score, grade",
    [
        (1.0, "A"), (0.90, "A"),
        (0.89, "B"), (0.80, "B"),
        (0.79, "C"), (0.70, "C"),
        (0.69, "D"), (0.60, "D"),
        (0.59, "F"), (0.0, "F"),
    ],
)
def test_accuracy_to_grade_boundaries(score: float, grade: str) -> None:
    assert accuracy_to_grade(score) == grade
    assert score_to_grade(score) == grade


def test_every_grade_has_a_caption() -> None:
    for g in ("A", "B", "C", "D", "F"):
        assert grade_caption(g)
    assert grade_caption("Z") == ""


@pytest.mark.parametrize(
    "label, leaf",
    [
        ("src/auth/session.py", "session.py"),
        ("Authentication", "Authentication"),
        ("a/b/", "b"),
        ("", ""),
    ],
)
def test_strip_path_keeps_only_the_leaf(label: str, leaf: str) -> None:
    assert strip_path(label) == leaf
