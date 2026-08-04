# src/examen/sessions.py
"""In-memory registry for live quiz sessions.

One registry per app instance — built in build_app, hung on app.state — so
sessions never leak between apps (test isolation) and finished sessions are
evicted instead of accumulating for the life of the process.

The registry is an in-process cache. SQLite stores the immutable artifact,
answer sequence, and current question needed to rebuild this state after a
restart; completed sessions remain entirely database-backed.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from threading import RLock

from examen.adaptive.loop import QuestionPool, SessionState
from examen.artifact.types import Artifact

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
    artifact: Artifact | None = None
    current_question_id: str | None = None
    current_question_shown_at: str | None = None


class SessionRegistry:
    """Owns the adaptive state, question pool, and on-screen question of
    every in-flight session."""

    def __init__(self, max_live: int = _MAX_LIVE) -> None:
        self._live: dict[str, _LiveSession] = {}
        self._max_live = max_live
        # SQLite serializes writes already; one bounded in-process lock keeps a
        # cache transition atomic with cap eviction and duplicate requests.
        self._lock = RLock()

    @contextmanager
    def locked(self, session_id: str) -> Iterator[None]:
        """Serialize cache and persistence transitions in this app instance."""
        del session_id  # One global lock also protects oldest-session eviction.
        with self._lock:
            yield

    def create(
        self,
        session_id: str,
        *,
        state: SessionState,
        pool: QuestionPool,
        artifact: Artifact | None = None,
    ) -> None:
        with self._lock:
            if len(self._live) >= self._max_live:
                # dict preserves insertion order, so the first key is the oldest.
                oldest = next(iter(self._live))
                self._live.pop(oldest, None)
            self._live[session_id] = _LiveSession(
                state=state,
                pool=pool,
                artifact=artifact,
            )

    def __contains__(self, session_id: str) -> bool:
        with self._lock:
            return session_id in self._live

    def state(self, session_id: str) -> SessionState:
        with self._lock:
            return self._live[session_id].state

    def pool(self, session_id: str) -> QuestionPool:
        with self._lock:
            return self._live[session_id].pool

    def artifact(self, session_id: str) -> Artifact:
        with self._lock:
            artifact = self._live[session_id].artifact
            if artifact is None:
                raise RuntimeError(f"live session {session_id!r} has no artifact snapshot")
            return artifact

    def current(self, session_id: str) -> str | None:
        with self._lock:
            return self._live[session_id].current_question_id

    def current_shown_at(self, session_id: str) -> str | None:
        with self._lock:
            return self._live[session_id].current_question_shown_at

    def set_current(self, session_id: str, question_id: str, *, shown_at: str) -> None:
        with self._lock:
            live = self._live[session_id]
            live.current_question_id = question_id
            live.current_question_shown_at = shown_at

    def discard(self, session_id: str) -> None:
        """Evict a finished (or abandoned) session. Idempotent."""
        with self._lock:
            self._live.pop(session_id, None)

    def clear(self) -> None:
        """Drop everything — equivalent to a process restart."""
        with self._lock:
            self._live.clear()
