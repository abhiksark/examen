# tests/smoke/test_session_expired.py
"""Irrecoverable persisted session state degrades to a friendly page."""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


@pytest.fixture
def client_and_db(tmp_path: Path) -> tuple[TestClient, Path]:
    db_path = tmp_path / "h.db"
    app = build_app(artifact_path=FIXTURE, history_db_path=db_path)
    return TestClient(app, raise_server_exceptions=False), db_path


def test_corrupt_persisted_current_question_shows_expired_page(
    client_and_db: tuple[TestClient, Path],
) -> None:
    client, db_path = client_and_db
    html = client.post("/session/start").text
    match = re.search(r"(/session/([^/]+)/question/([^/]+)/submit)", html)
    assert match, "session start did not render a submit action"
    action, session_id, _question_id = match.groups()

    # A normal restart is resumable. Deliberately make the persisted current
    # question disagree with the deterministic replay to exercise the safe
    # unavailable path instead.
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            "UPDATE session SET current_question_id = ? WHERE session_id = ?",
            ("irrecoverable-question-id", session_id),
        )

    cast(FastAPI, client.app).state.sessions.clear()

    r = client.post(
        action,
        data={"confidence": "4", "choice": "a"},
    )
    # 200 so the htmx body-swap still happens (htmx does not swap 4xx/5xx).
    assert r.status_code == 200
    assert "<title>Session unavailable — Examen</title>" in r.text
    assert "This session is unavailable" in r.text
    assert 'href="/start"' in r.text


def test_live_cache_cannot_overwrite_divergent_persisted_current_question(
    client_and_db: tuple[TestClient, Path],
) -> None:
    """A re-render must not repair durable state from a stale live cache."""
    client, db_path = client_and_db
    html = client.post("/session/start").text
    match = re.search(r"(/session/([^/]+)/question/([^/]+)/submit)", html)
    assert match, "session start did not render a submit action"
    action, session_id, _question_id = match.groups()

    with sqlite3.connect(str(db_path)) as conn:
        conn.execute(
            "UPDATE session SET current_question_id = ? WHERE session_id = ?",
            ("irrecoverable-question-id", session_id),
        )

    response = client.post(
        action,
        data={"confidence": "4", "choice": "a"},
    )

    assert response.status_code == 200
    assert "<title>Session unavailable — Examen</title>" in response.text
    assert "This session is unavailable" in response.text
    with sqlite3.connect(str(db_path)) as conn:
        persisted_current = conn.execute(
            "SELECT current_question_id FROM session WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
        answers = conn.execute(
            "SELECT question_id FROM answer WHERE session_id = ?",
            (session_id,),
        ).fetchall()
    assert persisted_current == "irrecoverable-question-id"
    assert answers == []
