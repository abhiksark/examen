# tests/smoke/test_share_card.py
"""The shareable results card must be self-contained and leak no file paths."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"

# Correct answers for the fixture (q1=b, q2/q5 full sets, q3=a, q4=a).
_ANSWERS: list[tuple[str, dict[str, list[str]]]] = [
    ("q1", {"choice": ["b"]}),
    ("q2", {"choice": [
        "src/auth/session.py", "src/auth/middleware.py", "src/api/users.py",
    ]}),
    ("q3", {"choice": ["a"]}),
    ("q4", {"choice": ["a"]}),
    ("q5", {"choice": ["src/api/users.py", "src/api/serializers.py"]}),
]


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    return TestClient(app)


def _complete_quiz(client: TestClient) -> str:
    html = client.post("/session/start").text
    m = re.search(r"/session/([^/]+)/question/", html)
    assert m, "could not extract session_id from /session/start"
    sid = m.group(1)
    for qid, choices in _ANSWERS:
        client.post(
            f"/session/{sid}/question/{qid}/submit",
            data={**choices, "confidence": "4"},
        )
    return sid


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
    assert "expired" in r.text.lower()
