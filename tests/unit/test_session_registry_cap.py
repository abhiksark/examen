# tests/unit/test_session_registry_cap.py
"""The live-session registry must not grow without bound (abandoned sessions)."""

from __future__ import annotations

from pathlib import Path

import pytest

from examen.adaptive.loop import QuestionPool, init_session_state
from examen.artifact.loader import load_artifact
from examen.runtime import question_pool_from_artifact
from examen.sessions import SessionRegistry

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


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


def test_registry_stores_artifact_and_current_question_display_time() -> None:
    artifact = load_artifact(FIXTURE)
    state = init_session_state(
        topic_ids=[topic["id"] for topic in artifact["topics"]],
        question_budget=len(artifact["questions"]),
    )
    pool = question_pool_from_artifact(artifact)
    registry = SessionRegistry(max_live=1)

    registry.create("s1", state=state, pool=pool, artifact=artifact)
    registry.set_current(
        "s1",
        "q4",
        shown_at="2026-08-04T10:00:00+00:00",
    )

    assert registry.artifact("s1") is artifact
    assert registry.state("s1") is state
    assert registry.pool("s1") is pool
    assert registry.current("s1") == "q4"
    assert registry.current_shown_at("s1") == "2026-08-04T10:00:00+00:00"


def test_registry_rejects_live_session_without_artifact_snapshot() -> None:
    state, pool = _mk()
    registry = SessionRegistry(max_live=1)
    registry.create("s1", state=state, pool=pool)

    with pytest.raises(RuntimeError, match="no artifact snapshot"):
        registry.artifact("s1")
