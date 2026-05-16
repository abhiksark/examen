# src/examen/adaptive/loop.py
"""Adaptive loop state machine.

Pure functions over dataclass state. No I/O.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

INITIAL_LEVEL = 2
MAX_LEVEL = 5
MIN_LEVEL = 1
DRILL_BUDGET_ON_ENTRY = 2


@dataclass
class TopicState:
    """Per-topic adaptive state."""

    level: int = INITIAL_LEVEL
    drilling: bool = False
    drill_budget: int = 0
    drill_ceiling: int = 0
    miscalib: float = 0.0
    questions_asked: int = 0
    floor_difficulty: int = 0  # lowest level user passed at; 0 = never


@dataclass
class SessionState:
    """Full adaptive session state."""

    topics: dict[str, TopicState]
    budget_remaining: int
    questions_answered: int = 0
    asked_question_ids: set[str] = field(default_factory=set)


def init_session_state(
    *, topic_ids: list[str], question_budget: int
) -> SessionState:
    """Initialize session state from topic IDs and total question budget."""
    if not topic_ids:
        raise ValueError("at least one topic required")
    if question_budget <= 0:
        raise ValueError(f"question budget must be > 0, got {question_budget}")
    return SessionState(
        topics={tid: TopicState() for tid in topic_ids},
        budget_remaining=question_budget,
    )


def on_correct(state: SessionState, *, topic_id: str) -> None:
    """Update state in place after a correct answer for topic_id."""
    t = state.topics[topic_id]
    # Record the pre-update level as a passed-at level (floor candidate)
    if t.floor_difficulty == 0 or t.level < t.floor_difficulty:
        t.floor_difficulty = t.level

    if t.drilling:
        t.level = min(t.level + 1, MAX_LEVEL)
        if t.level >= t.drill_ceiling or t.drill_budget == 0:
            t.drilling = False
    else:
        t.level = min(t.level + 1, MAX_LEVEL)


def on_wrong(state: SessionState, *, topic_id: str) -> None:
    """Update state in place after a wrong answer for topic_id."""
    t = state.topics[topic_id]

    if not t.drilling:
        # Entering a drill
        t.drill_ceiling = t.level
        t.drilling = True
        t.drill_budget = DRILL_BUDGET_ON_ENTRY
        t.level = max(t.level - 1, MIN_LEVEL)
    else:
        # Already drilling
        prev_level = t.level
        t.drill_budget -= 1
        t.level = max(t.level - 1, MIN_LEVEL)
        # Exit drill when budget is spent or we cannot go lower
        if t.drill_budget == 0 or (t.level == MIN_LEVEL and prev_level == MIN_LEVEL):
            t.drilling = False


class NoMoreQuestionsError(Exception):
    """No remaining questions match selection criteria."""


@dataclass
class QuestionPool:
    """All questions available for a session."""

    baseline: list[dict[str, Any]]
    drill_by_topic: dict[str, list[dict[str, Any]]]


def _pick_closest_difficulty(
    questions: list[dict[str, Any]],
    target_level: int,
    asked: set[str],
) -> dict[str, Any] | None:
    """Pick the unasked question closest to target_level (tiebreak: lower difficulty)."""
    candidates = [q for q in questions if q["id"] not in asked]
    if not candidates:
        return None
    candidates.sort(
        key=lambda q: (abs(q["difficulty"] - target_level), q["difficulty"])
    )
    return candidates[0]


def select_next_question(
    state: SessionState,
    pool: QuestionPool,
) -> dict[str, Any]:
    """Select the next question per the adaptive rules.

    Priority:
    1. If any topic is drilling and has drill_budget > 0, pick drill question for it.
    2. Otherwise baseline: pick lowest-coverage topic, closest difficulty to its level.
    """
    # Drilling has priority
    for topic_id, t in state.topics.items():
        if t.drilling and t.drill_budget > 0:
            drill_qs = pool.drill_by_topic.get(topic_id, [])
            q = _pick_closest_difficulty(drill_qs, t.level, state.asked_question_ids)
            if q is not None:
                return q
            # Out of drill questions; exit drill silently and fall through
            t.drilling = False

    # Baseline: lowest-coverage topic first
    topics_by_coverage = sorted(
        state.topics.items(),
        key=lambda kv: (kv[1].questions_asked, kv[0]),
    )
    for topic_id, t in topics_by_coverage:
        baseline_for_topic = [
            q for q in pool.baseline if q["topic_id"] == topic_id
        ]
        q = _pick_closest_difficulty(
            baseline_for_topic, t.level, state.asked_question_ids
        )
        if q is not None:
            return q

    raise NoMoreQuestionsError("All questions in pool exhausted")


def is_session_complete(state: SessionState) -> bool:
    """A session is complete when budget is spent OR every topic has a floor and no drill is active.
    """
    if state.budget_remaining <= 0:
        return True
    all_floors = all(
        t.floor_difficulty >= MIN_LEVEL for t in state.topics.values()
    )
    any_drilling = any(t.drilling for t in state.topics.values())
    return all_floors and not any_drilling
