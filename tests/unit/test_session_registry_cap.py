# tests/unit/test_session_registry_cap.py
"""The live-session registry must not grow without bound (abandoned sessions)."""

from __future__ import annotations

from examen.adaptive.loop import QuestionPool, init_session_state
from examen.sessions import SessionRegistry


def _mk() -> tuple:
    state = init_session_state(topic_ids=["a"], question_budget=1)
    pool = QuestionPool(baseline=[], drill_by_topic={})
    return state, pool


def test_registry_evicts_oldest_when_full() -> None:
    reg = SessionRegistry(max_live=3)
    for sid in ("s1", "s2", "s3"):
        state, pool = _mk()
        reg.create(sid, state=state, pool=pool)
    assert all(s in reg for s in ("s1", "s2", "s3"))

    # Fourth session evicts the oldest (s1), capping size at the limit.
    state, pool = _mk()
    reg.create("s4", state=state, pool=pool)
    assert "s1" not in reg
    assert all(s in reg for s in ("s2", "s3", "s4"))
