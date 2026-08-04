# tests/smoke/test_submit_current_question.py
"""Submitting a valid but non-current question must not mutate session state."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def _extract_form_action(html: str) -> tuple[str, str]:
    match = re.search(r"/session/([^/]+)/question/([^/]+)/submit", html)
    assert match, "no submit form action found"
    return match.group(1), match.group(2)


def _valid_payload(question: dict[str, Any]) -> dict[str, str | list[str]]:
    if question["type"] == "mc":
        return {"confidence": "4", "choice": question["answer"]["correct"]}
    return {"confidence": "4", "choice": question["answer"]["correct_set"]}


def test_direct_post_to_non_current_question_records_nothing(tmp_path: Path) -> None:
    artifact = json.loads(FIXTURE.read_text(encoding="utf-8"))
    db_path = tmp_path / "h.db"
    client = TestClient(
        build_app(artifact_path=FIXTURE, history_db_path=db_path),
        raise_server_exceptions=False,
    )

    start = client.post("/session/start")
    session_id, current_qid = _extract_form_action(start.text)
    other_question = next(q for q in artifact["questions"] if q["id"] != current_qid)

    response = client.post(
        f"/session/{session_id}/question/{other_question['id']}/submit",
        data=_valid_payload(other_question),
    )

    assert response.status_code == 200
    assert f"/session/{session_id}/question/{current_qid}/submit" in response.text

    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            "SELECT question_id FROM answer WHERE session_id = ?",
            (session_id,),
        ).fetchall()
    finally:
        conn.close()

    assert rows == []
