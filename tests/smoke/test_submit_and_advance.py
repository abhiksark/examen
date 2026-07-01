# tests/smoke/test_submit_and_advance.py
"""End-to-end smoke test: full session walking from start to results."""

import json
import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def _extract_sid(html: str) -> str:
    """Extract the dynamic session_id from a /session/start response HTML."""
    m = re.search(r"/session/([^/]+)/question/", html)
    assert m, "Could not extract session_id from /session/start response"
    return m.group(1)


@pytest.fixture
def client_and_db(tmp_path: Path) -> tuple[TestClient, Path]:
    db_path = tmp_path / "h.db"
    app = build_app(artifact_path=FIXTURE, history_db_path=db_path)
    return TestClient(app), db_path


def test_results_page_after_all_answered(
    client_and_db: tuple[TestClient, Path],
) -> None:
    """Walk through all 5 baseline questions with q4 deliberately wrong and verify
    grading is recorded, finalize succeeds, results render, and DB invariants hold."""
    client, db_path = client_and_db
    r = client.post("/session/start")
    sid = _extract_sid(r.text)
    # Correct answers per the fixture (q1=b, q2=full set, q3=a, q4=a, q5=full set).
    # Confidence 4 throughout.
    # q4 (api mc) is deliberately answered WRONG ('b' instead of 'a') so the api
    # topic enters drill mode after q4 and has no floor yet. This prevents early
    # completion after q4 (all-floors condition cannot be satisfied until q5 lands
    # correctly, which exits the api drill and sets the floor → 5 questions total).
    strategies: list[tuple[str, int, dict[str, list[str]]]] = [
        ("q1", 4, {"choice": ["b"]}),  # correct
        ("q2", 4, {"choice": [
            "src/auth/session.py",
            "src/auth/middleware.py",
            "src/api/users.py",
        ]}),  # correct
        ("q3", 4, {"choice": ["a"]}),  # correct
        ("q4", 4, {"choice": ["b"]}),  # wrong on purpose (correct is 'a')
        ("q5", 4, {"choice": [
            "src/api/users.py",
            "src/api/serializers.py",
        ]}),  # correct
    ]
    for qid, conf, choices in strategies:
        payload: dict[str, list[str] | str] = {**choices, "confidence": str(conf)}
        r = client.post(
            f"/session/{sid}/question/{qid}/submit",
            data=payload,
        )
        # Either next question screen (200) or redirect to results (303)
        assert r.status_code in (200, 303), (
            f"submit failed for {qid}: {r.status_code}\n{r.text[:300]}"
        )

    r = client.get(f"/session/{sid}/results")
    assert r.status_code == 200
    # Redesigned results screen: score/calibration in h1, heatmap section + topic cards.
    assert "Score" in r.text
    assert "Calibration" in r.text
    assert 'class="heatmap"' in r.text
    assert 'class="topic-card' in r.text
    # Revise CTA closes the retention loop (shown in non-demo builds).
    assert "examen revise --repo" in r.text

    # DB invariants
    conn = sqlite3.connect(str(db_path))
    try:
        # Session completed with all 5 questions
        row = conn.execute(
            "SELECT completed_at, total_questions_shown, overall_score "
            "FROM session WHERE session_id = ?",
            (sid,),
        ).fetchone()
        assert row[0] is not None, "session should be completed"
        assert row[1] == 5, "5 questions shown"
        # Overall score should be > 0 since most answers are correct
        assert row[2] > 0.5, f"overall_score should be > 0.5, got {row[2]}"

        # All 5 answer rows present
        ans_rows = conn.execute(
            "SELECT question_id, correctness FROM answer WHERE session_id = ? "
            "ORDER BY question_id",
            (sid,),
        ).fetchall()
        assert len(ans_rows) == 5, f"expected 5 answer rows, got {len(ans_rows)}"
        # q4 was wrong (correctness 0); q1/q2/q3/q5 were right (correctness 1)
        ans_by_qid = dict(ans_rows)
        assert ans_by_qid["q1"] == 1.0, f"q1 should be right, got {ans_by_qid['q1']}"
        assert ans_by_qid["q3"] == 1.0, f"q3 should be right, got {ans_by_qid['q3']}"
        assert ans_by_qid["q4"] == 0.0, f"q4 should be wrong, got {ans_by_qid['q4']}"
        # q2 and q5 use jaccard scoring — full match should be 1.0
        assert ans_by_qid["q2"] == 1.0, f"q2 should be 1.0, got {ans_by_qid['q2']}"
        assert ans_by_qid["q5"] == 1.0, f"q5 should be 1.0, got {ans_by_qid['q5']}"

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
    sid = _extract_sid(r.text)
    strategies = [
        ("q1", {"choice": ["b"]}),
        ("q2", {"choice": [
            "src/auth/session.py",
            "src/auth/middleware.py",
            "src/api/users.py",
        ]}),
        ("q3", {"choice": ["a"]}),
        ("q4", {"choice": ["a"]}),
        ("q5", {"choice": [
            "src/api/users.py",
            "src/api/serializers.py",
        ]}),
    ]
    for qid, choices in strategies:
        client.post(
            f"/session/{sid}/question/{qid}/submit",
            data={**choices, "confidence": "5"},
        )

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
    sid = _extract_sid(r_start.text)
    # Choice provided but no confidence — single combined endpoint requires both
    r = client.post(
        f"/session/{sid}/question/q1/submit",
        data={"choice": ["a"]},
    )
    assert r.status_code == 400


def test_submit_after_finalize_redirects_to_results(
    client_and_db: tuple[TestClient, Path],
) -> None:
    """Posting an extra submit after the session finalizes should redirect to results, not crash."""
    client, _ = client_and_db
    r = client.post("/session/start")
    sid = _extract_sid(r.text)
    # Walk all 5 questions correctly to finalize
    strategies = [
        ("q1", 4, {"choice": ["b"]}),
        ("q2", 4, {"choice": [
            "src/auth/session.py",
            "src/auth/middleware.py",
            "src/api/users.py",
        ]}),
        ("q3", 4, {"choice": ["a"]}),
        ("q4", 4, {"choice": ["a"]}),
        ("q5", 4, {"choice": [
            "src/api/users.py",
            "src/api/serializers.py",
        ]}),
    ]
    for qid, conf, choices in strategies:
        client.post(
            f"/session/{sid}/question/{qid}/submit",
            data={**choices, "confidence": str(conf)},
        )
    # Try one more submit; must redirect, not crash
    r = client.post(
        f"/session/{sid}/question/q5/submit",
        data={"choice": ["src/api/users.py"], "confidence": "4"},
        follow_redirects=False,
    )
    assert r.status_code == 303
    assert r.headers["location"] == f"/session/{sid}/results"
