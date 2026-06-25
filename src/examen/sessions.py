# src/examen/sessions.py
"""In-memory registry for live quiz sessions.

One registry per app instance — built in build_app, hung on app.state — so
sessions never leak between apps (test isolation) and finished sessions are
evicted instead of accumulating for the life of the process.

Single-process, in-memory by design: a restart loses in-flight sessions and
the serve layer degrades to a session-expired page. Completed sessions live
in SQLite and are unaffected.
"""

from __future__ import annotations

from dataclasses import dataclass

from examen.adaptive.loop import QuestionPool, SessionState

# ponytail: hard cap on concurrent live sessions. Completed sessions are
# discarded on finalize, but abandoned ones (user walks away) never finish, so
# on a public demo they would accumulate forever. When full, evict the oldest
# inserted session — it falls back to the session-expired page on its next
# submit. Swap for a per-session TTL only if real abandonment patterns warrant.
_MAX_LIVE = 512


@dataclass
class _LiveSession:
    state: SessionState
    pool: QuestionPool
    current_question_id: str | None = None


class SessionRegistry:
    """Owns the adaptive state, question pool, and on-screen question of
    every in-flight session."""

    def __init__(self, max_live: int = _MAX_LIVE) -> None:
        self._live: dict[str, _LiveSession] = {}
        self._max_live = max_live

    def create(self, session_id: str, *, state: SessionState, pool: QuestionPool) -> None:
        if len(self._live) >= self._max_live:
            # dict preserves insertion order, so the first key is the oldest.
            oldest = next(iter(self._live))
            self._live.pop(oldest, None)
        self._live[session_id] = _LiveSession(state=state, pool=pool)

    def __contains__(self, session_id: str) -> bool:
        return session_id in self._live

    def state(self, session_id: str) -> SessionState:
        return self._live[session_id].state

    def pool(self, session_id: str) -> QuestionPool:
        return self._live[session_id].pool

    def current(self, session_id: str) -> str | None:
        return self._live[session_id].current_question_id

    def set_current(self, session_id: str, question_id: str) -> None:
        self._live[session_id].current_question_id = question_id

    def discard(self, session_id: str) -> None:
        """Evict a finished (or abandoned) session. Idempotent."""
        self._live.pop(session_id, None)

    def clear(self) -> None:
        """Drop everything — equivalent to a process restart."""
        self._live.clear()
