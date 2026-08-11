# tests/unit/test_early_finish.py
"""Tests for early-finish results copy."""

from __future__ import annotations

from examen.viewmodel import early_finish_message


def test_early_finish_when_under_budget() -> None:
    msg = early_finish_message(questions_shown=2, baseline_budget=5)
    assert msg is not None
    assert "2 of up to 5" in msg
    assert "floor" in msg


def test_no_early_finish_when_full_budget() -> None:
    assert early_finish_message(questions_shown=5, baseline_budget=5) is None
    assert early_finish_message(questions_shown=6, baseline_budget=5) is None


def test_no_early_finish_when_zero_shown() -> None:
    assert early_finish_message(questions_shown=0, baseline_budget=5) is None
