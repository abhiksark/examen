# tests/smoke/test_event_loop_responsiveness.py
"""Blocking persistence work must not stall unrelated HTTP requests."""

from __future__ import annotations

import asyncio
import re
import sqlite3
import time
from collections.abc import Callable
from pathlib import Path
from threading import Event

import pytest
from httpx import ASGITransport, AsyncClient

import examen.serve as serve_module
from examen.recovery import RestoreStatus
from examen.serve import build_app
from examen.sessions import SessionRegistry

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


async def test_healthz_responds_while_resume_waits_on_blocking_work(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    transport = ASGITransport(app=app)
    entered = Event()
    release = Event()
    real_restore = serve_module.restore_session

    def blocking_restore(
        *,
        open_db: Callable[[], sqlite3.Connection],
        sessions: SessionRegistry,
        session_id: str,
    ) -> RestoreStatus:
        entered.set()
        release.wait(timeout=1.5)
        return real_restore(
            open_db=open_db,
            sessions=sessions,
            session_id=session_id,
        )

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        start = await client.post("/session/start")
        match = re.search(r"/session/([^/]+)/question/", start.text)
        assert match, "session start did not render a session"
        monkeypatch.setattr(serve_module, "restore_session", blocking_restore)

        began_at = time.monotonic()
        resume_task = asyncio.create_task(
            client.get(f"/session/{match.group(1)}/resume")
        )
        assert await asyncio.to_thread(entered.wait, 2.0)
        health = await client.get("/healthz")
        health_elapsed = time.monotonic() - began_at
        release.set()
        resumed = await resume_task

    assert health.status_code == 200
    assert health.text == "ok"
    assert health_elapsed < 1.0
    assert resumed.status_code == 200
