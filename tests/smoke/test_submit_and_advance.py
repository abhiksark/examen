# tests/smoke/test_submit_and_advance.py
"""End-to-end smoke test: full session walking from start to results."""

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def _extract_sid(html: str) -> str:
    """Extract the dynamic session_id from a /session/start response HTML."""
    m = re.search(r"/session/([^/]+)/question/", html)
    assert m, "Could not extract session_id from /session/start response"
    return m.group(1)


def _extract_submit(html: str) -> tuple[str, str] | None:
    m = re.search(r"/session/([^/]+)/question/([^/]+)/submit", html)
    if not m:
        return None
    return m.group(1), m.group(2)


def _answer_for(qid: str, *, wrong_api_mc: bool = False) -> dict[str, list[str]]:
    answers: dict[str, dict[str, list[str]]] = {
        "q1": {"choice": ["b"]},
        "q2": {
            "choice": [
                "src/auth/session.py",
                "src/auth/middleware.py",
                "src/api/users.py",
            ],
        },
        "q3": {"choice": ["a"]},
        "q4": {"choice": ["b" if wrong_api_mc else "a"]},
        "q5": {
            "choice": [
                "src/api/users.py",
                "src/api/serializers.py",
            ],
        },
        "d_auth_1": {"choice": ["a"]},
        "d_auth_2": {"choice": ["b"]},
        "d_bill_1": {"choice": ["a"]},
        "d_bill_2": {"choice": ["a"]},
        "d_api_1": {"choice": ["b" if wrong_api_mc else "a"]},
        "d_api_2": {"choice": ["a"]},
    }
    return answers[qid]


def _walk_session(
    client: TestClient,
    first_response: Any,
    *,
    confidence: int = 4,
    wrong_api_mc: bool = False,
    max_steps: int = 20,
) -> tuple[str, Any]:
    r = first_response
    seen_sid: str | None = None
    for _ in range(max_steps):
        submit = _extract_submit(r.text)
        if submit is None:
            assert seen_sid is not None
            return seen_sid, r
        sid, qid = submit
        seen_sid = sid
        r = client.post(
            f"/session/{sid}/question/{qid}/submit",
            data={
                **_answer_for(qid, wrong_api_mc=wrong_api_mc),
                "confidence": str(confidence),
            },
        )
        assert r.status_code in (200, 303), (
            f"submit failed for {qid}: {r.status_code}\n{r.text[:300]}"
        )
    raise AssertionError("session did not complete within max_steps")


@pytest.fixture
def client_and_db(tmp_path: Path) -> tuple[TestClient, Path]:
    db_path = tmp_path / "h.db"
    app = build_app(artifact_path=FIXTURE, history_db_path=db_path)
    return TestClient(app), db_path


def test_results_page_after_all_answered(
    client_and_db: tuple[TestClient, Path],
) -> None:
    """Follow the adaptive sequence with q4 wrong and verify persisted results."""
    client, db_path = client_and_db
    r = client.post("/session/start")
    sid, _ = _walk_session(client, r, wrong_api_mc=True)

    r = client.get(f"/session/{sid}/results")
    assert r.status_code == 200
    # Results distinguish correctness from calibration quality and confidence bias.
    assert "Accuracy" in r.text
    assert "calibration quality" in r.text
    assert "confidence bias" in r.text
    assert 'class="heatmap"' in r.text
    assert 'class="topic-card' in r.text
    # Revise CTA closes the retention loop (shown in non-demo builds).
    assert "examen revise --repo" in r.text

    # DB invariants
    conn = sqlite3.connect(str(db_path))
    try:
        # Session completed within the fixture's five-question budget.
        row = conn.execute(
            "SELECT completed_at, total_questions_shown, overall_score "
            "FROM session WHERE session_id = ?",
            (sid,),
        ).fetchone()
        assert row[0] is not None, "session should be completed"
        total_questions_shown = row[1]
        assert total_questions_shown == 5
        # Overall score should be > 0 since most answers are correct
        assert row[2] > 0.5, f"overall_score should be > 0.5, got {row[2]}"

        ans_rows = conn.execute(
            "SELECT question_id, correctness, is_drill FROM answer WHERE session_id = ? "
            "ORDER BY question_id",
            (sid,),
        ).fetchall()
        assert total_questions_shown == len(ans_rows)
        ans_by_qid = {question_id: correctness for question_id, correctness, _ in ans_rows}
        assert any(is_drill for _, _, is_drill in ans_rows)
        assert "q5" not in ans_by_qid, "the drill must replace a baseline question"
        for qid in ("q1", "q2", "q3", "q5"):
            if qid in ans_by_qid:
                assert ans_by_qid[qid] == 1.0, f"{qid} should be right"
        if "q4" in ans_by_qid:
            assert ans_by_qid["q4"] == 0.0, f"q4 should be wrong, got {ans_by_qid['q4']}"

        # 3 topic_session rows
        topic_count = conn.execute(
            "SELECT COUNT(*) FROM topic_session WHERE session_id = ?", (sid,),
        ).fetchone()[0]
        assert topic_count == 3
    finally:
        conn.close()


def test_weighted_scores_are_normalized(tmp_path: Path) -> None:
    """Importance weights should affect averages without pushing scores over 1.0."""
    data = json.loads(FIXTURE.read_text())
    data["questions"][0]["weight"] = 2.5
    artifact_path = tmp_path / "weighted.json"
    artifact_path.write_text(json.dumps(data))
    db_path = tmp_path / "h.db"
    client = TestClient(build_app(artifact_path=artifact_path, history_db_path=db_path))

    r = client.post("/session/start")
    sid, _ = _walk_session(client, r, confidence=5, wrong_api_mc=False)

    conn = sqlite3.connect(str(db_path))
    try:
        overall = conn.execute(
            "SELECT overall_score FROM session WHERE session_id = ?", (sid,),
        ).fetchone()[0]
        topic_scores = [
            row[0]
            for row in conn.execute(
                "SELECT topic_score FROM topic_session WHERE session_id = ?", (sid,),
            ).fetchall()
        ]
    finally:
        conn.close()

    assert overall == pytest.approx(1.0)
    assert topic_scores
    assert all(score == pytest.approx(1.0) for score in topic_scores)


def test_submit_blocked_without_confidence(
    client_and_db: tuple[TestClient, Path],
) -> None:
    client, _ = client_and_db
    r_start = client.post("/session/start")
    submit = _extract_submit(r_start.text)
    assert submit is not None
    sid, qid = submit
    # Choice provided but no confidence — single combined endpoint requires both
    r = client.post(
        f"/session/{sid}/question/{qid}/submit",
        data=_answer_for(qid),
    )
    assert r.status_code == 400


def test_submit_after_finalize_redirects_to_results(
    client_and_db: tuple[TestClient, Path],
) -> None:
    """Posting an extra submit after the session finalizes should redirect to results, not crash."""
    client, _ = client_and_db
    r = client.post("/session/start")
    sid, _ = _walk_session(client, r, confidence=4, wrong_api_mc=False)
    # Try one more submit; must redirect, not crash
    r = client.post(
        f"/session/{sid}/question/q1/submit",
        data={**_answer_for("q1"), "confidence": "4"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    assert r.headers["location"] == f"/session/{sid}/results"
