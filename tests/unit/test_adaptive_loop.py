# tests/unit/test_adaptive_loop.py
"""Tests for adaptive loop state machine."""

import pytest

from examen.adaptive.loop import (
    SessionState,
    TopicState,
    init_session_state,
)


def test_init_session_state_basic() -> None:
    state = init_session_state(
        topic_ids=["auth", "billing"],
        question_budget=10,
    )
    assert state.budget_remaining == 10
    assert state.questions_answered == 0
    assert set(state.topics.keys()) == {"auth", "billing"}
    for t in state.topics.values():
        assert t.level == 2
        assert t.drilling is False
        assert t.drill_budget == 0
        assert t.drill_ceiling == 0
        assert t.miscalib == 0.0
        assert t.questions_asked == 0


def test_init_empty_topics() -> None:
    with pytest.raises(ValueError, match="at least one topic"):
        init_session_state(topic_ids=[], question_budget=10)


def test_init_invalid_budget() -> None:
    with pytest.raises(ValueError, match="budget"):
        init_session_state(topic_ids=["a"], question_budget=0)
