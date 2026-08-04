# tests/smoke/test_results_review.py
"""The results screen renders the retention review and the spaced re-quiz plan."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"

# Correct answers for every question the adaptive runner may render, except q4.
# q4 is answered WRONG at high confidence -> a confident-wrong review item.
_ANSWERS: dict[str, dict[str, list[str]]] = {
    "q1": {"choice": ["b"]},
    "q2": {"choice": [
        "src/auth/session.py", "src/auth/middleware.py", "src/api/users.py",
    ]},
    "q3": {"choice": ["a"]},
    "q4": {"choice": ["b"]},  # wrong on purpose (correct is 'a')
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
            data={**_ANSWERS[question_id], "confidence": "5"},
            follow_redirects=False,
        )
        assert response.status_code in {200, 303}
        if response.status_code == 303:
            assert response.headers["location"] == f"/session/{session_id}/results"
            return session_id
    raise AssertionError("quiz did not complete within 20 rendered questions")


def test_results_renders_review_and_plan(client: TestClient) -> None:
    sid = _complete_quiz(client)
    # The live session is discarded on finalize, so this GET is already the
    # post-expiry path: the review must come from the DB + saved artifact snapshot.
    body = client.get(f"/session/{sid}/results").text

    # Review section present, built with native <details> (no JS).
    assert 'class="review"' in body
    assert "<details" in body
    assert "What to revisit" in body

    # The confident-wrong card (q4) is first and flagged.
    first_card = body.split("<details", 2)[1]
    assert "review-card--confident_wrong" in first_card
    assert "Sure" in first_card  # the "Sure — and wrong" tag

    # The correct answer must live in the <details> body (hidden until expand),
    # never in the <summary> — that's the whole generation-effect point.
    after_first_summary = body.split("</summary>", 1)[1]
    assert "Correct answer:" in after_first_summary

    # Forward plan closes the page with the spaced re-quiz command.
    assert 'class="results__plan"' in body
    assert "examen revise --repo" in body
    assert "3 days" in body
