# tests/smoke/test_empty_answer_guard.py
"""The submit endpoint must reject zero-choice submissions for both question types.

Without this guard, a scripted POST (or an old browser that ignores `required`)
could submit an empty `choice` for a blast_radius question and be graded as
"100% correct" by the Jaccard formula on an empty set vs. the correct set.
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"

VALID_CHOICE_BY_QID = {
    "q1": "b",
    "q2": "src/auth/session.py",
    "q3": "a",
    "q4": "a",
    "q5": "src/api/users.py",
    "d_auth_1": "a",
    "d_auth_2": "b",
    "d_bill_1": "a",
    "d_bill_2": "a",
    "d_api_1": "a",
    "d_api_2": "a",
}


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    return TestClient(app)


def _start(client: TestClient) -> tuple[str, str]:
    html = client.post("/session/start").text
    m = re.search(r"/session/([^/]+)/question/([^/]+)/submit", html)
    assert m, "no submit URL"
    return m.group(1), m.group(2)


def _valid_choice(qid: str) -> str:
    return VALID_CHOICE_BY_QID[qid]


def _artifact_with_only_question(tmp_path: Path, qid: str) -> Path:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    question = next(q for q in data["questions"] if q["id"] == qid)
    data["topics"] = [t for t in data["topics"] if t["id"] == question["topic_id"]]
    data["questions"] = [question]
    data["drill_questions"] = {
        question["topic_id"]: data["drill_questions"].get(question["topic_id"], [])
    }
    artifact_path = tmp_path / f"{qid}.json"
    artifact_path.write_text(json.dumps(data), encoding="utf-8")
    return artifact_path


def test_blast_radius_rejects_empty_choice(tmp_path: Path) -> None:
    artifact_path = _artifact_with_only_question(tmp_path, "q2")
    client = TestClient(
        build_app(artifact_path=artifact_path, history_db_path=tmp_path / "h.db")
    )
    sid, qid = _start(client)
    r = client.post(
        f"/session/{sid}/question/{qid}/submit", data={"confidence": "2"},
    )
    assert r.status_code == 400
    assert "at least one" in r.text.lower()


def test_mc_rejects_empty_choice(tmp_path: Path) -> None:
    artifact_path = _artifact_with_only_question(tmp_path, "q1")
    client = TestClient(
        build_app(artifact_path=artifact_path, history_db_path=tmp_path / "h.db")
    )
    sid, qid = _start(client)
    r = client.post(
        f"/session/{sid}/question/{qid}/submit", data={"confidence": "2"},
    )
    assert r.status_code == 400


@pytest.mark.parametrize(
    ("qid", "choices"),
    [
        ("q1", ["not-an-option"]),
        ("q2", ["not-a-candidate"]),
        ("q2", ["src/auth/session.py", "src/auth/session.py"]),
    ],
)
def test_submit_rejects_forged_or_duplicate_choices_without_advancing(
    tmp_path: Path,
    qid: str,
    choices: list[str],
) -> None:
    artifact_path = _artifact_with_only_question(tmp_path, qid)
    db_path = tmp_path / "h.db"
    client = TestClient(build_app(artifact_path=artifact_path, history_db_path=db_path))
    sid, current_qid = _start(client)

    response = client.post(
        f"/session/{sid}/question/{current_qid}/submit",
        data={"confidence": "2", "choice": choices},
    )

    assert response.status_code == 400
    with sqlite3.connect(str(db_path)) as conn:
        answer_count = conn.execute(
            "SELECT COUNT(*) FROM answer WHERE session_id = ?",
            (sid,),
        ).fetchone()[0]
        durable_current = conn.execute(
            "SELECT current_question_id FROM session WHERE session_id = ?",
            (sid,),
        ).fetchone()[0]
    assert answer_count == 0
    assert durable_current == current_qid


def test_submit_rejects_missing_confidence(client: TestClient) -> None:
    sid, qid = _start(client)
    r = client.post(
        f"/session/{sid}/question/{qid}/submit", data={"choice": _valid_choice(qid)},
    )
    assert r.status_code == 400
    assert "confidence" in r.text.lower()


def test_submit_rejects_out_of_range_confidence(client: TestClient) -> None:
    sid, qid = _start(client)
    r = client.post(
        f"/session/{sid}/question/{qid}/submit",
        data={"confidence": "9", "choice": _valid_choice(qid)},
    )
    assert r.status_code == 400


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"confidence": "9", "choice": "b"}, "confidence out of range"),
        ({"confidence": "2", "choice": "not-an-option"}, "invalid answer selection"),
    ],
)
def test_htmx_invalid_submission_rerenders_current_question_with_error(
    tmp_path: Path,
    payload: dict[str, str],
    message: str,
) -> None:
    artifact_path = _artifact_with_only_question(tmp_path, "q1")
    db_path = tmp_path / "h.db"
    client = TestClient(build_app(artifact_path=artifact_path, history_db_path=db_path))
    sid, qid = _start(client)
    action = f"/session/{sid}/question/{qid}/submit"

    response = client.post(
        action,
        data=payload,
        headers={"HX-Request": "true"},
    )

    assert response.status_code == 200
    assert f'role="alert">{message}' in response.text
    assert f'hx-post="{action}"' in response.text
    with sqlite3.connect(str(db_path)) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM answer WHERE session_id = ?",
            (sid,),
        ).fetchone()[0] == 0
