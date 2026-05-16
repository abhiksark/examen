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


from examen.adaptive.loop import on_correct


def test_on_correct_baseline_escalates() -> None:
    state = init_session_state(topic_ids=["auth"], question_budget=10)
    state.topics["auth"].level = 2
    on_correct(state, topic_id="auth")
    assert state.topics["auth"].level == 3
    assert state.topics["auth"].drilling is False


def test_on_correct_baseline_caps_at_max() -> None:
    state = init_session_state(topic_ids=["auth"], question_budget=10)
    state.topics["auth"].level = 5
    on_correct(state, topic_id="auth")
    assert state.topics["auth"].level == 5  # capped


def test_on_correct_during_drill_advances_level() -> None:
    state = init_session_state(topic_ids=["auth"], question_budget=10)
    t = state.topics["auth"]
    t.level = 2
    t.drilling = True
    t.drill_budget = 2
    t.drill_ceiling = 3
    on_correct(state, topic_id="auth")
    assert t.level == 3
    # Recovered to ceiling -> exit drill
    assert t.drilling is False


def test_on_correct_during_drill_below_ceiling_stays_drilling() -> None:
    state = init_session_state(topic_ids=["auth"], question_budget=10)
    t = state.topics["auth"]
    t.level = 1
    t.drilling = True
    t.drill_budget = 2
    t.drill_ceiling = 4
    on_correct(state, topic_id="auth")
    assert t.level == 2
    assert t.drilling is True  # haven't recovered to ceiling yet


def test_on_correct_during_drill_records_floor() -> None:
    """Floor is the lowest level passed during drilling."""
    state = init_session_state(topic_ids=["auth"], question_budget=10)
    t = state.topics["auth"]
    t.level = 1
    t.drilling = True
    t.drill_budget = 2
    t.drill_ceiling = 3
    t.floor_difficulty = 0
    on_correct(state, topic_id="auth")
    # Passed at level 1, so floor is now 1
    assert t.floor_difficulty == 1


from examen.adaptive.loop import on_wrong


def test_on_wrong_baseline_enters_drill() -> None:
    state = init_session_state(topic_ids=["auth"], question_budget=10)
    t = state.topics["auth"]
    t.level = 3
    on_wrong(state, topic_id="auth")
    assert t.drilling is True
    assert t.drill_ceiling == 3       # remembered the missed level
    assert t.drill_budget == 2
    assert t.level == 2               # dropped one notch


def test_on_wrong_baseline_at_level_1_drops_to_1() -> None:
    state = init_session_state(topic_ids=["auth"], question_budget=10)
    t = state.topics["auth"]
    t.level = 1
    on_wrong(state, topic_id="auth")
    assert t.level == 1               # cannot go below MIN_LEVEL
    assert t.drilling is True


def test_on_wrong_during_drill_decrements_budget() -> None:
    state = init_session_state(topic_ids=["auth"], question_budget=10)
    t = state.topics["auth"]
    t.drilling = True
    t.drill_budget = 2
    t.drill_ceiling = 4
    t.level = 3
    on_wrong(state, topic_id="auth")
    assert t.drill_budget == 1
    assert t.level == 2
    assert t.drilling is True


def test_on_wrong_during_drill_exits_at_zero_budget() -> None:
    state = init_session_state(topic_ids=["auth"], question_budget=10)
    t = state.topics["auth"]
    t.drilling = True
    t.drill_budget = 1
    t.drill_ceiling = 4
    t.level = 2
    on_wrong(state, topic_id="auth")
    assert t.drill_budget == 0
    assert t.drilling is False        # exited; floor not found (stays 0)


def test_on_wrong_during_drill_exits_at_level_1() -> None:
    state = init_session_state(topic_ids=["auth"], question_budget=10)
    t = state.topics["auth"]
    t.drilling = True
    t.drill_budget = 2
    t.drill_ceiling = 4
    t.level = 2
    on_wrong(state, topic_id="auth")
    assert t.level == 1
    assert t.drilling is True         # budget remaining
    on_wrong(state, topic_id="auth")
    assert t.level == 1
    assert t.drilling is False        # exited at level 1


from examen.adaptive.loop import (
    NoMoreQuestionsError,
    QuestionPool,
    select_next_question,
)


def _q(qid: str, topic: str, difficulty: int, is_drill: bool = False) -> dict[str, object]:
    return {
        "id": qid, "topic_id": topic, "difficulty": difficulty,
        "is_drill": is_drill, "type": "mc", "weight": 1.0,
        "context": {"files": []}, "prompt": "", "answer": {},
        "verification": {"source": "codegraph"},
    }


def test_select_baseline_rotates_topics() -> None:
    state = init_session_state(topic_ids=["a", "b"], question_budget=10)
    pool = QuestionPool(
        baseline=[
            _q("q1", "a", 2), _q("q2", "a", 2),
            _q("q3", "b", 2), _q("q4", "b", 2),
        ],
        drill_by_topic={"a": [], "b": []},
    )
    first = select_next_question(state, pool)
    state.asked_question_ids.add(first["id"])
    state.topics[first["topic_id"]].questions_asked += 1
    second = select_next_question(state, pool)
    assert first["topic_id"] != second["topic_id"]


def test_select_baseline_matches_level() -> None:
    state = init_session_state(topic_ids=["a"], question_budget=10)
    state.topics["a"].level = 3
    pool = QuestionPool(
        baseline=[_q("q1", "a", 2), _q("q2", "a", 3), _q("q3", "a", 5)],
        drill_by_topic={"a": []},
    )
    q = select_next_question(state, pool)
    assert q["difficulty"] == 3


def test_select_baseline_closest_difficulty_when_no_exact() -> None:
    state = init_session_state(topic_ids=["a"], question_budget=10)
    state.topics["a"].level = 3
    pool = QuestionPool(
        baseline=[_q("q1", "a", 1), _q("q2", "a", 5)],
        drill_by_topic={"a": []},
    )
    q = select_next_question(state, pool)
    # Either is equidistant; deterministic tiebreak: prefer lower
    assert q["difficulty"] == 1


def test_select_drill_when_drilling() -> None:
    state = init_session_state(topic_ids=["a", "b"], question_budget=10)
    state.topics["a"].drilling = True
    state.topics["a"].drill_budget = 2
    state.topics["a"].level = 2
    pool = QuestionPool(
        baseline=[_q("q1", "a", 3), _q("q2", "b", 3)],
        drill_by_topic={
            "a": [_q("d1", "a", 1, is_drill=True), _q("d2", "a", 2, is_drill=True)],
            "b": [],
        },
    )
    q = select_next_question(state, pool)
    assert q["is_drill"] is True
    assert q["topic_id"] == "a"
    assert q["difficulty"] == 2  # matches level


def test_select_skips_already_asked() -> None:
    state = init_session_state(topic_ids=["a"], question_budget=10)
    state.asked_question_ids.add("q1")
    pool = QuestionPool(
        baseline=[_q("q1", "a", 2), _q("q2", "a", 2)],
        drill_by_topic={"a": []},
    )
    q = select_next_question(state, pool)
    assert q["id"] == "q2"


def test_select_raises_when_exhausted() -> None:
    state = init_session_state(topic_ids=["a"], question_budget=10)
    state.asked_question_ids = {"q1"}
    pool = QuestionPool(baseline=[_q("q1", "a", 2)], drill_by_topic={"a": []})
    with pytest.raises(NoMoreQuestionsError):
        select_next_question(state, pool)


from examen.adaptive.loop import is_session_complete


def test_complete_when_budget_zero() -> None:
    state = init_session_state(topic_ids=["a"], question_budget=1)
    state.budget_remaining = 0
    assert is_session_complete(state) is True


def test_complete_when_all_floors_found() -> None:
    state = init_session_state(topic_ids=["a", "b"], question_budget=10)
    state.topics["a"].floor_difficulty = 2
    state.topics["b"].floor_difficulty = 3
    assert is_session_complete(state) is True


def test_not_complete_when_budget_and_no_floor() -> None:
    state = init_session_state(topic_ids=["a"], question_budget=10)
    assert is_session_complete(state) is False


def test_not_complete_when_still_drilling() -> None:
    state = init_session_state(topic_ids=["a", "b"], question_budget=10)
    state.topics["a"].floor_difficulty = 2
    state.topics["b"].drilling = True
    state.topics["b"].drill_budget = 1
    assert is_session_complete(state) is False
