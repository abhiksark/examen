# tests/smoke/test_graceful_not_found.py
"""Stale/forged links must degrade to a friendly 200 page, never 4xx/5xx.

htmx ignores 4xx/5xx responses, so a raised HTTPException would leave the user
staring at the old screen (or a raw error). Every lost-session path returns the
    session-unavailable page with 200 instead.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    return TestClient(app, raise_server_exceptions=False)


def test_submit_to_unknown_question_id_is_graceful(client: TestClient) -> None:
    html = client.post("/session/start").text
    m = re.search(r"/session/([^/]+)/question/([^/]+)/submit", html)
    assert m
    sid = m.group(1)

    r = client.post(
        f"/session/{sid}/question/does-not-exist/submit",
        data={"confidence": "3", "choice": "a"},
    )
    assert r.status_code == 200
    assert "<title>Session unavailable — Examen</title>" in r.text
    assert "This session is unavailable" in r.text
    assert 'href="/start"' in r.text


def test_results_for_unknown_session_is_graceful(client: TestClient) -> None:
    r = client.get("/session/nope-nope/results")
    assert r.status_code == 200
    assert "<title>Session unavailable — Examen</title>" in r.text
    assert "This session is unavailable" in r.text
