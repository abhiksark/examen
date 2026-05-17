# tests/smoke/test_confidence_lock.py
"""Smoke tests for the confidence-lock semantics."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    return TestClient(app)


def _start(client: TestClient) -> str:
    """Start a session and return the dynamic session_id from the response HTML."""
    html = client.post("/session/start").text
    m = re.search(r"/session/([^/]+)/question/", html)
    assert m, "Could not extract session_id from /session/start response"
    return m.group(1)


def test_post_confidence_returns_stage2_with_options(client: TestClient) -> None:
    sid = _start(client)
    r = client.post(
        f"/session/{sid}/question/q1/confidence",
        data={"confidence": "4"},
    )
    assert r.status_code == 200
    html = r.text
    # Stage-2 must reveal MC options
    assert "Raises TokenExpiredError" in html
    # New copy: locked-chip-row with "locked at N · <label>" microcopy
    assert "locked at 4" in html
    assert "pretty sure" in html


def test_stage2_blocked_without_prior_confidence(client: TestClient) -> None:
    sid = _start(client)
    # Try to access stage 2 GET directly without POSTing confidence
    r = client.get(f"/session/{sid}/question/q1/answer")
    assert r.status_code == 409  # confidence not committed


def test_cannot_resubmit_confidence_for_same_question(client: TestClient) -> None:
    sid = _start(client)
    r1 = client.post(
        f"/session/{sid}/question/q1/confidence",
        data={"confidence": "3"},
    )
    assert r1.status_code == 200
    r2 = client.post(
        f"/session/{sid}/question/q1/confidence",
        data={"confidence": "5"},
    )
    assert r2.status_code == 409  # already committed
