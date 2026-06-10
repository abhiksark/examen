# tests/smoke/test_session_expired.py
"""A server restart mid-session must degrade to a friendly page, not a 500.

Adaptive state lives in process memory. After a restart the state for an
in-flight session is gone; submitting against it used to raise KeyError.
The contract now: the user gets a "session expired" page with a way to
start over.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import examen.serve as serve_mod
from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    return TestClient(app, raise_server_exceptions=False)


def test_submit_after_restart_shows_expired_page(client: TestClient) -> None:
    html = client.post("/session/start").text
    m = re.search(r"/session/([^/]+)/question/([^/]+)/submit", html)
    assert m
    sid, qid = m.group(1), m.group(2)

    # Simulate a server restart: in-memory session state is gone.
    serve_mod._SESSION_STATES.clear()
    serve_mod._SESSION_POOLS.clear()
    serve_mod._SESSION_CURRENT.clear()

    r = client.post(
        f"/session/{sid}/question/{qid}/submit",
        data={"confidence": "4", "choice": "a"},
    )
    # 200 so the htmx body-swap still happens (htmx does not swap 4xx/5xx).
    assert r.status_code == 200
    assert "expired" in r.text.lower()
    assert 'href="/start"' in r.text
