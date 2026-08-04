# tests/smoke/test_submit_idempotent.py
"""Duplicate submits must be idempotent, never a 500.

The answer table has PRIMARY KEY (session_id, question_id), so a double-click
on the submit button (or a network retry) used to raise an unhandled
sqlite3.IntegrityError. The contract now: a repeat submit for an
already-answered question re-renders whatever is currently on screen and
records nothing.
"""

from __future__ import annotations

import re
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
    return TestClient(app, raise_server_exceptions=False), db_path


def _start(client: TestClient) -> tuple[str, str]:
    """Start a session; return (session_id, first_question_id)."""
    html = client.post("/session/start").text
    m = re.search(r"/session/([^/]+)/question/([^/]+)/submit", html)
    assert m, "no submit URL in /session/start response"
    return m.group(1), m.group(2)


def test_double_submit_is_idempotent(
    client_and_db: tuple[TestClient, Path],
) -> None:
    client, db_path = client_and_db
    sid, qid = _start(client)

    r1 = client.post(
        f"/session/{sid}/question/{qid}/submit",
        data={"confidence": "4", "choice": "a"},
    )
    assert r1.status_code == 200

    # The duplicate (double-click / retry) must not 500 and must not
    # record a second answer.
    r2 = client.post(
        f"/session/{sid}/question/{qid}/submit",
        data={"confidence": "4", "choice": "a"},
    )
    assert r2.status_code == 200, f"duplicate submit returned {r2.status_code}"

    conn = sqlite3.connect(str(db_path))
    try:
        count = conn.execute(
            "SELECT COUNT(*) FROM answer WHERE session_id = ? AND question_id = ?",
            (sid, qid),
        ).fetchone()[0]
    finally:
        conn.close()
    assert count == 1, f"expected 1 answer row, got {count}"


def test_double_submit_rerenders_current_question(
    client_and_db: tuple[TestClient, Path],
) -> None:
    """The duplicate response shows the question currently on screen (the one
    the first submit advanced to), so a double-clicking user sees no glitch."""
    client, _ = client_and_db
    sid, qid = _start(client)

    r1 = client.post(
        f"/session/{sid}/question/{qid}/submit",
        data={"confidence": "4", "choice": "a"},
    )
    next_q = re.search(r"/question/([^/]+)/submit", r1.text)
    assert next_q, "first submit should render the next question"

    r2 = client.post(
        f"/session/{sid}/question/{qid}/submit",
        data={"confidence": "4", "choice": "a"},
    )
    again = re.search(r"/question/([^/]+)/submit", r2.text)
    assert again, "duplicate submit should re-render a question screen"
    assert again.group(1) == next_q.group(1)


def test_quiz_completes_normally_after_duplicate_submit(
    client_and_db: tuple[TestClient, Path],
) -> None:
    """A duplicate mid-quiz must not corrupt adaptive state or the budget."""
    client, db_path = client_and_db
    sid, first_qid = _start(client)

    r = client.post(
        f"/session/{sid}/question/{first_qid}/submit",
        data={"confidence": "4", "choice": "a"},
    )
    # Fire the duplicate, then finish the quiz normally.
    client.post(
        f"/session/{sid}/question/{first_qid}/submit",
        data={"confidence": "4", "choice": "a"},
    )
    for _ in range(20):  # bounded walk; fixture budget is five questions
        m = re.search(r"/session/[^/]+/question/([^/]+)/submit", r.text)
        if not m:
            break
        choice = re.search(r'name="choice"\s+value="([^"]+)"', r.text)
        assert choice
        r = client.post(
            f"/session/{sid}/question/{m.group(1)}/submit",
            data={"confidence": "3", "choice": choice.group(1)},
            follow_redirects=True,
        )
    assert "heatmap" in r.text, "quiz should reach results"

    # The adaptive loop may legitimately finish early (all floors set, no
    # drill active), so the invariant is not "== 5". It is: the finalized
    # count matches the answer rows exactly — a duplicate that slipped
    # through would break this in either direction.
    conn = sqlite3.connect(str(db_path))
    try:
        shown = conn.execute(
            "SELECT total_questions_shown FROM session WHERE session_id = ?",
            (sid,),
        ).fetchone()[0]
        answered = conn.execute(
            "SELECT COUNT(*) FROM answer WHERE session_id = ?", (sid,),
        ).fetchone()[0]
        dupes = conn.execute(
            "SELECT COUNT(*) FROM ("
            "  SELECT question_id FROM answer WHERE session_id = ?"
            "  GROUP BY question_id HAVING COUNT(*) > 1)",
            (sid,),
        ).fetchone()[0]
    finally:
        conn.close()
    assert dupes == 0
    assert shown == answered, f"shown={shown} != answered={answered}"
