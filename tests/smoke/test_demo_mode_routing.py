# tests/smoke/test_demo_mode_routing.py
"""When EXAMEN_DEMO_MODE=1: / serves landing, /demo serves quiz start with banner.
   When unset: / serves quiz start (unchanged), /demo 404s."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def test_default_mode_root_serves_quiz_start(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("EXAMEN_DEMO_MODE", raising=False)
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    client = TestClient(app)

    root = client.get("/")
    assert root.status_code in (200, 307)  # / redirects to /start
    # Follow through to /start
    start = client.get("/start")
    assert start.status_code == 200
    assert "Begin" in start.text

    demo = client.get("/demo")
    assert demo.status_code == 404


def test_demo_mode_root_serves_landing_and_demo_serves_quiz(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("EXAMEN_DEMO_MODE", "1")
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    client = TestClient(app)

    root = client.get("/")
    assert root.status_code == 200
    # Stub landing template must include the tagline
    assert "you will get a d" in root.text.lower()
    assert "confidence &times; correctness" in root.text.lower()
    assert "knowledge &times; calibration" not in root.text.lower()

    demo = client.get("/demo")
    assert demo.status_code == 200
    assert "Begin" in demo.text
    assert "hosted demo" in demo.text.lower()
