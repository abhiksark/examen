# tests/smoke/test_persisted_runtime_contracts.py
"""Regression coverage for persisted quiz state and result semantics."""

from __future__ import annotations

import json
import re
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Barrier
from typing import Any

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def _write_artifact(
    tmp_path: Path,
    *,
    filename: str,
    question_ids: tuple[str, ...],
) -> tuple[Path, dict[str, Any]]:
    """Write a valid, focused artifact derived from the golden fixture."""
    artifact: dict[str, Any] = json.loads(FIXTURE.read_text(encoding="utf-8"))
    artifact["quiz_id"] = f"{filename}-quiz"
    artifact["questions"] = [
        question for question in artifact["questions"] if question["id"] in question_ids
    ]
    topic_ids = {question["topic_id"] for question in artifact["questions"]}
    artifact["topics"] = [
        topic for topic in artifact["topics"] if topic["id"] in topic_ids
    ]
    artifact["drill_questions"] = {topic_id: [] for topic_id in topic_ids}
    artifact_path = tmp_path / f"{filename}.json"
    artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
    return artifact_path, artifact


def _questions_by_id(artifact: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Index baseline and drill questions by artifact ID."""
    questions = {question["id"]: question for question in artifact["questions"]}
    for drills in artifact["drill_questions"].values():
        questions.update({question["id"]: question for question in drills})
    return questions


def _extract_submit_action(html: str) -> tuple[str, str, str]:
    """Return session ID, question ID, and the rendered submit URL."""
    match = re.search(r"(/session/([^/]+)/question/([^/]+)/submit)", html)
    assert match, "no rendered question submit action found"
    return match.group(2), match.group(3), match.group(1)


def _payload(
    question: dict[str, Any],
    *,
    confidence: int,
    correct: bool = True,
    choices: list[str] | None = None,
) -> dict[str, str | list[str]]:
    """Build a valid form payload for either supported question type."""
    if choices is None and question["type"] == "mc":
        correct_choice = question["answer"]["correct"]
        if correct:
            choices = [correct_choice]
        else:
            choices = [
                option["id"]
                for option in question["answer"]["options"]
                if option["id"] != correct_choice
            ][:1]
    elif choices is None:
        correct_set = list(question["answer"]["correct_set"])
        if correct:
            choices = correct_set
        else:
            choices = [
                candidate
                for candidate in question["answer"]["candidates"]
                if candidate not in correct_set
            ][:1]
    assert choices, "the smoke-test payload must contain at least one choice"
    return {"confidence": str(confidence), "choice": choices}


def _complete_one_question_wrong(
    client: TestClient,
    artifact: dict[str, Any],
    *,
    confidence: int,
) -> str:
    """Complete a one-question artifact incorrectly via its rendered action."""
    start = client.post("/session/start")
    session_id, question_id, action = _extract_submit_action(start.text)
    response = client.post(
        action,
        data=_payload(
            _questions_by_id(artifact)[question_id],
            confidence=confidence,
            correct=False,
        ),
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == f"/session/{session_id}/results"
    return session_id


def test_accuracy_drives_card_grade_and_heatmap_for_low_confidence_wrong_answer(
    tmp_path: Path,
) -> None:
    """A calibrated wrong answer is still 0% correct, never an A or rightmost cell."""
    artifact_path, artifact = _write_artifact(
        tmp_path,
        filename="accuracy",
        question_ids=("q1",),
    )
    db_path = tmp_path / "history.db"
    client = TestClient(build_app(artifact_path=artifact_path, history_db_path=db_path))
    session_id = _complete_one_question_wrong(client, artifact, confidence=1)

    with sqlite3.connect(str(db_path)) as conn:
        session_row = conn.execute(
            "SELECT overall_score, overall_accuracy FROM session WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        topic_row = conn.execute(
            "SELECT topic_score, topic_accuracy FROM topic_session WHERE session_id = ?",
            (session_id,),
        ).fetchone()

    assert session_row is not None
    assert topic_row is not None
    assert session_row == pytest.approx((1.0, 0.0))
    assert topic_row == pytest.approx((1.0, 0.0))

    results = client.get(f"/session/{session_id}/results")
    assert results.status_code == 200
    heatmap_cells = re.findall(
        r'<div class="heatmap__cell[^\"]*">(.*?)</div>',
        results.text,
        flags=re.DOTALL,
    )
    assert len(heatmap_cells) == 15
    assert "Auth" in heatmap_cells[10], "low-confidence wrong belongs bottom-left"
    assert "Auth" not in heatmap_cells[14], "calibration score must not place it at right"

    card = client.get(f"/session/{session_id}/card")
    assert card.status_code == 200
    assert 'class="grade grade-F"' in card.text
    assert "0% correct" in card.text
    assert "100% correct" not in card.text


def test_final_accuracy_uses_question_weights_for_mixed_answers(tmp_path: Path) -> None:
    """A heavy wrong answer must outweigh a light correct answer in aggregates."""
    artifact_path, artifact = _write_artifact(
        tmp_path,
        filename="weighted-accuracy",
        question_ids=("q1", "q2"),
    )
    questions = _questions_by_id(artifact)
    questions["q1"]["weight"] = 2.5
    questions["q2"]["weight"] = 1
    artifact_path.write_text(json.dumps(artifact), encoding="utf-8")
    db_path = tmp_path / "history.db"
    client = TestClient(build_app(artifact_path=artifact_path, history_db_path=db_path))

    response = client.post("/session/start")
    session_id: str | None = None
    for _ in range(2):
        session_id, question_id, action = _extract_submit_action(response.text)
        response = client.post(
            action,
            data=_payload(
                questions[question_id],
                confidence=3,
                correct=question_id == "q2",
            ),
            follow_redirects=False,
        )
    assert session_id is not None
    assert response.status_code == 303

    with sqlite3.connect(str(db_path)) as conn:
        overall_accuracy = conn.execute(
            "SELECT overall_accuracy FROM session WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
        topic_accuracy = conn.execute(
            "SELECT topic_accuracy FROM topic_session WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]

    assert overall_accuracy == pytest.approx(1 / 3.5)
    assert topic_accuracy == pytest.approx(1 / 3.5)


def test_review_shows_the_selected_mc_and_blast_radius_choices(tmp_path: Path) -> None:
    """Correction cards distinguish the user's choices from the correct answers."""
    artifact_path, artifact = _write_artifact(
        tmp_path,
        filename="selected-choices",
        question_ids=("q1", "q2"),
    )
    blast = _questions_by_id(artifact)["q2"]
    blast["answer"]["candidates"][-1] = "src/selected-only.py"
    artifact_path.write_text(json.dumps(artifact), encoding="utf-8")

    db_path = tmp_path / "history.db"
    client = TestClient(build_app(artifact_path=artifact_path, history_db_path=db_path))
    questions = _questions_by_id(artifact)
    response = client.post("/session/start")
    session_id: str | None = None
    for _ in range(2):
        session_id, question_id, action = _extract_submit_action(response.text)
        question = questions[question_id]
        choices = (
            ["a"]
            if question["type"] == "mc"
            else ["src/auth/session.py", "src/selected-only.py"]
        )
        response = client.post(
            action,
            data=_payload(question, confidence=5, choices=choices),
            follow_redirects=False,
        )
        if response.status_code == 303:
            break
    assert session_id is not None
    assert response.status_code == 303

    review = client.get(f"/session/{session_id}/results")
    assert review.status_code == 200
    assert "Returns None" in review.text
    assert "src/selected-only.py" in review.text
    assert "Raises TokenExpiredError" in review.text
    assert "src/auth/middleware.py" in review.text


def test_completed_review_uses_its_immutable_artifact_snapshot(tmp_path: Path) -> None:
    """A later server artifact cannot rewrite an earlier session's review."""
    original_path, original = _write_artifact(
        tmp_path,
        filename="original",
        question_ids=("q1",),
    )
    original_question = original["questions"][0]
    original_question["prompt"] = "ORIGINAL SNAPSHOT PROMPT"
    original_question["answer"]["options"][1]["text"] = "ORIGINAL CORRECT ANSWER"
    original_path.write_text(json.dumps(original), encoding="utf-8")

    replacement_path, replacement = _write_artifact(
        tmp_path,
        filename="replacement",
        question_ids=("q1",),
    )
    replacement_question = replacement["questions"][0]
    replacement_question["prompt"] = "REPLACEMENT LIVE PROMPT"
    replacement_question["answer"]["options"][1]["text"] = "REPLACEMENT CORRECT ANSWER"
    replacement_path.write_text(json.dumps(replacement), encoding="utf-8")

    db_path = tmp_path / "history.db"
    original_client = TestClient(
        build_app(artifact_path=original_path, history_db_path=db_path)
    )
    session_id = _complete_one_question_wrong(original_client, original, confidence=5)

    with sqlite3.connect(str(db_path)) as conn:
        snapshot_json = conn.execute(
            "SELECT artifact_json FROM session WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
    assert snapshot_json is not None
    assert json.loads(snapshot_json)["questions"][0]["prompt"] == "ORIGINAL SNAPSHOT PROMPT"

    replacement_client = TestClient(
        build_app(artifact_path=replacement_path, history_db_path=db_path)
    )
    review = replacement_client.get(f"/session/{session_id}/results")
    assert review.status_code == 200
    assert "ORIGINAL SNAPSHOT PROMPT" in review.text
    assert "ORIGINAL CORRECT ANSWER" in review.text
    assert "REPLACEMENT LIVE PROMPT" not in review.text
    assert "REPLACEMENT CORRECT ANSWER" not in review.text


def test_completed_topic_labels_use_the_immutable_session_snapshot(tmp_path: Path) -> None:
    """A later stable-topic rename cannot rewrite an earlier result page."""
    artifact_path, artifact = _write_artifact(
        tmp_path,
        filename="topic-label",
        question_ids=("q1",),
    )
    original_label = artifact["topics"][0]["label"]
    db_path = tmp_path / "history.db"
    client = TestClient(build_app(artifact_path=artifact_path, history_db_path=db_path))
    session_id = _complete_one_question_wrong(client, artifact, confidence=5)

    with sqlite3.connect(str(db_path)) as conn:
        conn.execute("UPDATE topic SET current_label = 'DRIFTED TOPIC LABEL'")

    results = client.get(f"/session/{session_id}/results")
    assert results.status_code == 200
    assert original_label in results.text
    assert "DRIFTED TOPIC LABEL" not in results.text


def test_unfinished_session_resumes_after_build_app_restarts(tmp_path: Path) -> None:
    """Persisted answers and current question reconstruct the adaptive session."""
    artifact_path, artifact = _write_artifact(
        tmp_path,
        filename="resume",
        question_ids=("q1", "q2"),
    )
    db_path = tmp_path / "history.db"
    first_client = TestClient(
        build_app(artifact_path=artifact_path, history_db_path=db_path)
    )
    questions = _questions_by_id(artifact)

    start = first_client.post("/session/start")
    session_id, first_question_id, first_action = _extract_submit_action(start.text)
    first_answer = first_client.post(
        first_action,
        data=_payload(questions[first_question_id], confidence=5, correct=False),
        follow_redirects=False,
    )
    assert first_answer.status_code == 200
    resumed_session_id, current_question_id, current_action = _extract_submit_action(
        first_answer.text
    )
    assert resumed_session_id == session_id
    assert current_question_id != first_question_id

    with sqlite3.connect(str(db_path)) as conn:
        persisted_current, original_shown_at = conn.execute(
            "SELECT current_question_id, current_question_shown_at "
            "FROM session WHERE session_id = ?",
            (session_id,),
        ).fetchone()
    assert persisted_current == current_question_id
    assert original_shown_at is not None

    restarted_client = TestClient(
        build_app(artifact_path=artifact_path, history_db_path=db_path)
    )
    start_page = restarted_client.get("/start")
    assert f'href="/session/{session_id}/resume"' in start_page.text
    resume_page = restarted_client.get(f"/session/{session_id}/resume")
    resumed_session_id, resumed_question_id, resumed_action = _extract_submit_action(
        resume_page.text
    )
    assert (resumed_session_id, resumed_question_id) == (
        session_id,
        current_question_id,
    )
    assert resumed_action == current_action
    completed = restarted_client.post(
        resumed_action,
        data=_payload(questions[current_question_id], confidence=5, correct=False),
        follow_redirects=False,
    )
    assert completed.status_code == 303
    assert completed.headers["location"] == f"/session/{session_id}/results"

    with sqlite3.connect(str(db_path)) as conn:
        completed_at = conn.execute(
            "SELECT completed_at FROM session WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
        answer_count = conn.execute(
            "SELECT COUNT(*) FROM answer WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
        resumed_shown_at = conn.execute(
            "SELECT shown_at FROM answer WHERE session_id = ? AND question_id = ?",
            (session_id, current_question_id),
        ).fetchone()[0]
    assert completed_at is not None
    assert answer_count == 2
    assert resumed_shown_at == original_shown_at


def test_question_display_time_survives_non_current_rerender(tmp_path: Path) -> None:
    """Answer timing starts at first render and is not reset by a forged submit."""
    artifact_path, artifact = _write_artifact(
        tmp_path,
        filename="display-time",
        question_ids=("q1", "q2"),
    )
    db_path = tmp_path / "history.db"
    client = TestClient(build_app(artifact_path=artifact_path, history_db_path=db_path))
    questions = _questions_by_id(artifact)

    start = client.post("/session/start")
    session_id, current_question_id, current_action = _extract_submit_action(start.text)
    other_question_id = next(
        question_id for question_id in questions if question_id != current_question_id
    )
    with sqlite3.connect(str(db_path)) as conn:
        first_shown_at = conn.execute(
            "SELECT current_question_shown_at FROM session WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
    assert first_shown_at is not None

    rerender = client.post(
        f"/session/{session_id}/question/{other_question_id}/submit",
        data=_payload(questions[other_question_id], confidence=4),
    )
    assert rerender.status_code == 200
    rerendered_session_id, rerendered_question_id, rerendered_action = (
        _extract_submit_action(rerender.text)
    )
    assert (rerendered_session_id, rerendered_question_id, rerendered_action) == (
        session_id,
        current_question_id,
        current_action,
    )

    with sqlite3.connect(str(db_path)) as conn:
        rerendered_shown_at = conn.execute(
            "SELECT current_question_shown_at FROM session WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
    assert rerendered_shown_at == first_shown_at

    time.sleep(0.01)
    answered = client.post(
        current_action,
        data=_payload(questions[current_question_id], confidence=4),
        follow_redirects=False,
    )
    assert answered.status_code in {200, 303}

    with sqlite3.connect(str(db_path)) as conn:
        shown_at, answered_at = conn.execute(
            "SELECT shown_at, answered_at FROM answer "
            "WHERE session_id = ? AND question_id = ?",
            (session_id, current_question_id),
        ).fetchone()
    assert shown_at == first_shown_at
    assert datetime.fromisoformat(shown_at) < datetime.fromisoformat(answered_at)


def test_concurrent_final_submit_is_idempotent(tmp_path: Path) -> None:
    """Two same-process final submits both redirect and persist one answer."""
    artifact_path, artifact = _write_artifact(
        tmp_path,
        filename="concurrent-final",
        question_ids=("q1",),
    )
    db_path = tmp_path / "history.db"
    app = build_app(artifact_path=artifact_path, history_db_path=db_path)
    first_client = TestClient(app, raise_server_exceptions=False)
    second_client = TestClient(app, raise_server_exceptions=False)
    start = first_client.post("/session/start")
    session_id, question_id, action = _extract_submit_action(start.text)
    payload = _payload(_questions_by_id(artifact)[question_id], confidence=5)
    barrier = Barrier(2, timeout=30)

    def submit(client: TestClient) -> int:
        barrier.wait()
        return client.post(action, data=payload, follow_redirects=False).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(submit, [first_client, second_client]))

    assert statuses == [303, 303]
    with sqlite3.connect(str(db_path)) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM answer WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0] == 1


def test_concurrent_apps_final_submit_is_idempotent(tmp_path: Path) -> None:
    """SQLite serializes final submits across independent app registries."""
    artifact_path, artifact = _write_artifact(
        tmp_path,
        filename="concurrent-app-final",
        question_ids=("q1",),
    )
    db_path = tmp_path / "history.db"
    first_client = TestClient(
        build_app(artifact_path=artifact_path, history_db_path=db_path),
        raise_server_exceptions=False,
    )
    second_client = TestClient(
        build_app(artifact_path=artifact_path, history_db_path=db_path),
        raise_server_exceptions=False,
    )
    start = first_client.post("/session/start")
    session_id, question_id, action = _extract_submit_action(start.text)
    payload = _payload(_questions_by_id(artifact)[question_id], confidence=5)
    barrier = Barrier(2, timeout=30)

    def submit(client: TestClient) -> int:
        barrier.wait()
        return client.post(action, data=payload, follow_redirects=False).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(submit, [first_client, second_client]))

    assert statuses == [303, 303]
    with sqlite3.connect(str(db_path)) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM answer WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0] == 1


def test_concurrent_apps_can_start_sessions_for_the_same_repo(tmp_path: Path) -> None:
    """Atomic repo/session initialization prevents a first-start uniqueness race."""
    artifact_path, _artifact = _write_artifact(
        tmp_path,
        filename="concurrent-start",
        question_ids=("q1",),
    )
    db_path = tmp_path / "history.db"
    clients = [
        TestClient(
            build_app(artifact_path=artifact_path, history_db_path=db_path),
            raise_server_exceptions=False,
        )
        for _ in range(2)
    ]
    barrier = Barrier(2, timeout=30)

    def start(client: TestClient) -> int:
        barrier.wait()
        return client.post("/session/start").status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(start, clients))

    assert statuses == [200, 200]
    with sqlite3.connect(str(db_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM repo").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM session").fetchone()[0] == 2
        assert conn.execute(
            "SELECT COUNT(*) FROM session WHERE current_question_id IS NOT NULL"
        ).fetchone()[0] == 2


def test_resume_and_submit_reconcile_stale_cross_app_caches(tmp_path: Path) -> None:
    """Another app's durable advance supersedes every process-local cache."""
    artifact_path, artifact = _write_artifact(
        tmp_path,
        filename="stale-caches",
        question_ids=("q1", "q4"),
    )
    db_path = tmp_path / "history.db"
    clients = [
        TestClient(build_app(artifact_path=artifact_path, history_db_path=db_path))
        for _ in range(3)
    ]
    first_client, resume_client, submit_client = clients
    questions = _questions_by_id(artifact)

    start = first_client.post("/session/start")
    session_id, first_question_id, first_action = _extract_submit_action(start.text)
    assert first_question_id == "q4"
    for stale_client in (resume_client, submit_client):
        stale = stale_client.get(f"/session/{session_id}/resume")
        assert _extract_submit_action(stale.text)[1] == first_question_id

    advanced = first_client.post(
        first_action,
        data=_payload(questions[first_question_id], confidence=5),
        follow_redirects=False,
    )
    assert advanced.status_code == 200
    _, durable_question_id, durable_action = _extract_submit_action(advanced.text)
    assert durable_question_id == "q1"

    resumed = resume_client.get(f"/session/{session_id}/resume")
    assert _extract_submit_action(resumed.text)[1] == durable_question_id
    completed = submit_client.post(
        durable_action,
        data=_payload(questions[durable_question_id], confidence=5),
        follow_redirects=False,
    )
    assert completed.status_code == 303

    with sqlite3.connect(str(db_path)) as conn:
        assert conn.execute(
            "SELECT question_id FROM answer WHERE session_id = ? "
            "ORDER BY answer_sequence",
            (session_id,),
        ).fetchall() == [("q4",), ("q1",)]


def test_concurrent_apps_cannot_move_durable_progress_backward(tmp_path: Path) -> None:
    """A stale restorer reconciles after another app advances the same session."""
    artifact_path, artifact = _write_artifact(
        tmp_path,
        filename="concurrent-apps",
        question_ids=("q1", "q4"),
    )
    db_path = tmp_path / "history.db"
    first_client = TestClient(
        build_app(artifact_path=artifact_path, history_db_path=db_path),
        raise_server_exceptions=False,
    )
    second_client = TestClient(
        build_app(artifact_path=artifact_path, history_db_path=db_path),
        raise_server_exceptions=False,
    )
    start = first_client.post("/session/start")
    session_id, question_id, action = _extract_submit_action(start.text)
    assert question_id == "q4"
    payload = _payload(_questions_by_id(artifact)[question_id], confidence=5)
    barrier = Barrier(2, timeout=30)

    def submit(client: TestClient) -> tuple[int, str]:
        barrier.wait()
        response = client.post(action, data=payload, follow_redirects=False)
        return response.status_code, response.text

    with ThreadPoolExecutor(max_workers=2) as executor:
        responses = list(executor.map(submit, [first_client, second_client]))

    assert [status for status, _body in responses] == [200, 200]
    assert all("/question/q1/submit" in body for _status, body in responses)
    with sqlite3.connect(str(db_path)) as conn:
        answer_ids = conn.execute(
            "SELECT question_id FROM answer WHERE session_id = ?",
            (session_id,),
        ).fetchall()
        persisted_current = conn.execute(
            "SELECT current_question_id FROM session WHERE session_id = ?",
            (session_id,),
        ).fetchone()[0]
    assert answer_ids == [("q4",)]
    assert persisted_current == "q1"
