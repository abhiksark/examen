# tests/unit/test_store_repo_session.py
"""Tests for repo and session CRUD."""

from datetime import datetime, timezone
from pathlib import Path

import sqlite3

import pytest

from examen.store.repo import upsert_repo
from examen.store.schema import open_db
from examen.store.session import (
    AnswerRecord,
    SessionRecord,
    finalize_session,
    insert_answer,
    insert_session,
    list_sessions_for_repo,
    load_in_progress_session,
)


def _conn(tmp_path: Path) -> sqlite3.Connection:
    return open_db(tmp_path / "h.db")


def test_upsert_repo_creates(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    rec = upsert_repo(conn, canonical_path="/foo/bar", display_name="bar")
    assert rec.repo_id > 0
    assert rec.display_name == "bar"


def test_upsert_repo_idempotent(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    r1 = upsert_repo(conn, canonical_path="/foo/bar", display_name="bar")
    r2 = upsert_repo(conn, canonical_path="/foo/bar", display_name="bar-renamed")
    assert r1.repo_id == r2.repo_id
    assert r2.display_name == "bar-renamed"


def test_insert_and_list_session(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    repo = upsert_repo(conn, canonical_path="/foo", display_name="foo")
    insert_session(conn, SessionRecord(
        session_id="s1", repo_id=repo.repo_id, commit_sha="abc",
        branch="main", mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="claude-opus-4-7",
        codegraph_version="2.3.3",
        generated_at=datetime.now(timezone.utc).isoformat(),
    ))
    sessions = list_sessions_for_repo(conn, repo_id=repo.repo_id)
    assert len(sessions) == 1
    assert sessions[0]["session_id"] == "s1"


def test_insert_answer_and_finalize(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    repo = upsert_repo(conn, canonical_path="/foo", display_name="foo")
    insert_session(conn, SessionRecord(
        session_id="s1", repo_id=repo.repo_id, commit_sha="abc",
        branch="main", mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="m", codegraph_version="v",
        generated_at=datetime.now(timezone.utc).isoformat(),
    ))
    conn.execute(
        "INSERT INTO topic(repo_id, stable_key, current_label) VALUES(?, ?, ?)",
        (repo.repo_id, "k1", "auth"),
    )
    topic_id = conn.execute("SELECT topic_id FROM topic").fetchone()[0]
    insert_answer(conn, AnswerRecord(
        session_id="s1", question_id="q1", topic_id=topic_id,
        question_type="mc", difficulty=2, is_drill=False,
        confidence=4, correctness=1.0, score=0.9375,
        miscalibration_delta=-0.25,
        shown_at="2026-05-17T10:00:00Z", answered_at="2026-05-17T10:00:10Z",
    ))
    finalize_session(conn, session_id="s1", total_questions_shown=1,
                    overall_score=0.9375, overall_calibration=-0.25)
    s = list_sessions_for_repo(conn, repo_id=repo.repo_id)[0]
    assert s["completed_at"] is not None
    assert s["overall_score"] == pytest.approx(0.9375)


def test_load_in_progress_returns_none_when_completed(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    repo = upsert_repo(conn, canonical_path="/f", display_name="f")
    insert_session(conn, SessionRecord(
        session_id="s1", repo_id=repo.repo_id, commit_sha="c",
        branch=None, mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="m", codegraph_version="v",
        generated_at="2026-05-17T10:00:00Z",
    ))
    finalize_session(conn, session_id="s1", total_questions_shown=0,
                    overall_score=0.0, overall_calibration=0.0)
    assert load_in_progress_session(conn, session_id="s1") is None


def test_load_in_progress_returns_session_when_incomplete(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    repo = upsert_repo(conn, canonical_path="/f", display_name="f")
    insert_session(conn, SessionRecord(
        session_id="s2", repo_id=repo.repo_id, commit_sha="c",
        branch=None, mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="m", codegraph_version="v",
        generated_at="2026-05-17T10:00:00Z",
    ))
    s = load_in_progress_session(conn, session_id="s2")
    assert s is not None
    assert s["session_id"] == "s2"
