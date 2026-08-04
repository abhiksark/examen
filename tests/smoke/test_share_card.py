# tests/smoke/test_share_card.py
"""The shareable results card must be self-contained and leak no file paths."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"

# Correct answers for every question the adaptive runner may render.
_ANSWERS: dict[str, dict[str, list[str]]] = {
    "q1": {"choice": ["b"]},
    "q2": {"choice": [
        "src/auth/session.py", "src/auth/middleware.py", "src/api/users.py",
    ]},
    "q3": {"choice": ["a"]},
    "q4": {"choice": ["a"]},
    "q5": {"choice": ["src/api/users.py", "src/api/serializers.py"]},
    "d_auth_1": {"choice": ["a"]},
    "d_auth_2": {"choice": ["b"]},
    "d_bill_1": {"choice": ["a"]},
    "d_bill_2": {"choice": ["a"]},
    "d_api_1": {"choice": ["a"]},
    "d_api_2": {"choice": ["a"]},
}


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    return TestClient(app)


def _complete_quiz(client: TestClient) -> str:
    response = client.post("/session/start")
    session_id: str | None = None
    for _ in range(20):
        match = re.search(
            r"(/session/([^/]+)/question/([^/]+)/submit)",
            response.text,
        )
        assert match, "quiz did not render the next submit action"
        action, session_id, question_id = match.groups()
        response = client.post(
            action,
            data={**_ANSWERS[question_id], "confidence": "4"},
            follow_redirects=False,
        )
        assert response.status_code in {200, 303}
        if response.status_code == 303:
            assert response.headers["location"] == f"/session/{session_id}/results"
            return session_id
    raise AssertionError("quiz did not complete within 20 rendered questions")


def test_card_is_self_contained_and_path_free(client: TestClient) -> None:
    sid = _complete_quiz(client)

    # Results page links to the card.
    results = client.get(f"/session/{sid}/results").text
    assert f"/session/{sid}/card" in results
    assert "Share card" in results

    r = client.get(f"/session/{sid}/card")
    assert r.status_code == 200
    body = r.text

    # Self-contained: inline styles, no external CSS/JS reference.
    assert "<style>" in body
    assert "/static/" not in body
    # Carries a letter grade and the install CTA.
    assert re.search(r'class="grade grade-[ABCDF]"', body)
    assert "pip install examen" in body
    # Privacy: no repo file paths leak onto a shareable artifact.
    assert "src/auth/session.py" not in body
    assert "src/" not in body


def test_card_for_unknown_session_is_graceful(client: TestClient) -> None:
    r = client.get("/session/does-not-exist/card")
    assert r.status_code == 200
    assert "<title>Session unavailable — Examen</title>" in r.text
    assert "This session is unavailable" in r.text
