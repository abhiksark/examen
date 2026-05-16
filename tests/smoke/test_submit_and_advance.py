# tests/smoke/test_submit_and_advance.py
"""End-to-end smoke test: full session walking from start to results."""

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


def test_results_page_after_all_answered(client_and_db: tuple[TestClient, Path]) -> None:
    """Walk through all 5 questions and confirm the results page renders + DB has aggregates."""
    client, db_path = client_and_db
    client.post("/session/start")
    sid = "fixture-small-01"
    # Walk through each fixture question. Pick "a" for MC and first candidate for blast_radius.
    # Confidence 3 throughout.
    strategies = [
        ("q1", 3, [("choice", "a")]),
        ("q2", 3, [("choice", "src/auth/session.py")]),
        ("q3", 3, [("choice", "a")]),
        ("q4", 3, [("choice", "a")]),
        ("q5", 3, [("choice", "src/api/users.py")]),
    ]
    for qid, conf, choices in strategies:
        r1 = client.post(
            f"/session/{sid}/question/{qid}/confidence",
            data={"confidence": str(conf)},
        )
        assert r1.status_code == 200, f"confidence POST failed for {qid}"
        r2 = client.post(
            f"/session/{sid}/question/{qid}/submit",
            data=choices,  # type: ignore[arg-type]
        )
        # Either next stage-1 (200) or redirect to results (303)
        assert r2.status_code in (200, 303), f"submit failed for {qid}: {r2.status_code}"

    r = client.get(f"/session/{sid}/results")
    assert r.status_code == 200
    assert "Overall" in r.text
    assert "Topic heatmap" in r.text

    # DB invariants
    conn = sqlite3.connect(str(db_path))
    try:
        row = conn.execute(
            "SELECT completed_at, total_questions_shown FROM session WHERE session_id = ?",
            (sid,),
        ).fetchone()
        assert row[0] is not None, "session should be completed"
        assert row[1] == 5, "5 questions shown"
        ans_count = conn.execute(
            "SELECT COUNT(*) FROM answer WHERE session_id = ?", (sid,),
        ).fetchone()[0]
        assert ans_count == 5
        topic_count = conn.execute(
            "SELECT COUNT(*) FROM topic_session WHERE session_id = ?", (sid,),
        ).fetchone()[0]
        assert topic_count == 3  # auth, billing, api
    finally:
        conn.close()


def test_submit_blocked_without_confidence(client_and_db: tuple[TestClient, Path]) -> None:
    client, _ = client_and_db
    client.post("/session/start")
    # Try to submit q1 without committing confidence first
    r = client.post(
        "/session/fixture-small-01/question/q1/submit",
        data=[("choice", "a")],  # type: ignore[arg-type]
    )
    assert r.status_code == 409
