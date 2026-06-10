# tests/smoke/test_empty_answer_guard.py
"""The submit endpoint must reject zero-choice submissions for both question types.

Without this guard, a scripted POST (or an old browser that ignores `required`)
could submit an empty `choice` for a blast_radius question and be graded as
"100% correct" by the Jaccard formula on an empty set vs. the correct set.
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
    return TestClient(app)


def _start(client: TestClient) -> str:
    html = client.post("/session/start").text
    m = re.search(r"/session/([^/]+)/question/", html)
    assert m, "no session_id"
    return m.group(1)


def test_blast_radius_rejects_empty_choice(client: TestClient) -> None:
    sid = _start(client)
    # q2 in the fixture is a blast_radius question. Confidence supplied, no choice.
    r = client.post(
        f"/session/{sid}/question/q2/submit", data={"confidence": "2"},
    )
    assert r.status_code == 400
    assert "at least one" in r.text.lower()


def test_mc_rejects_empty_choice(client: TestClient) -> None:
    sid = _start(client)
    # q1 in the fixture is mc. Confidence supplied, no choice.
    r = client.post(
        f"/session/{sid}/question/q1/submit", data={"confidence": "2"},
    )
    assert r.status_code == 400


def test_submit_rejects_missing_confidence(client: TestClient) -> None:
    sid = _start(client)
    r = client.post(
        f"/session/{sid}/question/q1/submit", data={"choice": "a"},
    )
    assert r.status_code == 400
    assert "confidence" in r.text.lower()


def test_submit_rejects_out_of_range_confidence(client: TestClient) -> None:
    sid = _start(client)
    r = client.post(
        f"/session/{sid}/question/q1/submit",
        data={"confidence": "9", "choice": "a"},
    )
    assert r.status_code == 400
