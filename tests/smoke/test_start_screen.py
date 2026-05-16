# tests/smoke/test_start_screen.py
"""Smoke tests for the start screen."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    return TestClient(app)


def test_root_redirects_to_start(client: TestClient) -> None:
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert r.headers["location"] == "/start"


def test_start_screen_renders_metadata(client: TestClient) -> None:
    r = client.get("/start")
    assert r.status_code == 200
    html = r.text
    assert "fixture-small-01" in html  # quiz_id
    assert "abc1234"[:7] in html        # commit short
    assert "diff" in html               # mode
    # All three topics rendered
    assert "Authentication" in html
    assert "Billing" in html
    assert "API routes" in html


def test_start_screen_has_start_button(client: TestClient) -> None:
    r = client.get("/start")
    assert "Start quiz" in r.text
    assert 'hx-post="/session/start"' in r.text
