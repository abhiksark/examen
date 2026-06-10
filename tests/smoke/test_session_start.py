# tests/smoke/test_session_start.py
"""Smoke tests for /session/start and stage 1 rendering."""

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


@pytest.fixture
def client_and_db(tmp_path: Path) -> tuple[TestClient, Path]:
    db_path = tmp_path / "h.db"
    app = build_app(artifact_path=FIXTURE, history_db_path=db_path)
    return TestClient(app), db_path


def test_session_start_creates_session_and_returns_question_screen(
    client_and_db: tuple[TestClient, Path],
) -> None:
    client, _ = client_and_db
    r = client.post("/session/start")
    assert r.status_code == 200
    html = r.text
    # Merged single-screen flow: confidence chips, answer options, and a
    # disabled-until-both-picked submit button must all be on this page.
    assert "How confident" in html
    assert "Submit answer" in html
    assert 'id="submit-btn" disabled' in html
    assert 'name="confidence"' in html
    assert 'name="choice"' in html


def test_session_start_persists_session_row(client_and_db: tuple[TestClient, Path]) -> None:
    client, db_path = client_and_db
    client.post("/session/start")
    conn = sqlite3.connect(str(db_path))
    rows = conn.execute("SELECT session_id FROM session").fetchall()
    conn.close()
    assert len(rows) == 1
