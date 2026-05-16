# tests/smoke/test_serve_basic.py
"""Basic smoke tests for the FastAPI app."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    return TestClient(app)


def test_app_serves_health(client: TestClient) -> None:
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_app_serves_static_css(client: TestClient) -> None:
    r = client.get("/static/examen.css")
    assert r.status_code == 200
    assert "text/css" in r.headers["content-type"]
