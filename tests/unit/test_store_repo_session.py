# tests/unit/test_store_repo_session.py
"""Tests for repo and session CRUD plus the CLI read queries."""

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from examen.store import queries
from examen.store.repo import upsert_repo
from examen.store.schema import open_db
from examen.store.session import (
    AnswerRecord,
    SessionRecord,
    TopicSessionRecord,
    finalize_session,
    get_current_question,
    get_session_artifact_json,
    insert_answer,
    insert_session,
    insert_topic_session,
    latest_resumable_session,
    list_answers,
    set_current_question,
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
        generated_at=datetime.now(UTC).isoformat(),
        artifact_json='{"quiz_id":"quiz-1"}',
    ))
    sessions = queries.recent_sessions(conn, repo_id=repo.repo_id, limit=20)
    assert len(sessions) == 1
    assert sessions[0][0] == "s1"  # session_id
    assert get_session_artifact_json(conn, session_id="s1") == '{"quiz_id":"quiz-1"}'
    assert get_session_artifact_json(conn, session_id="missing") is None
    with pytest.raises(sqlite3.IntegrityError, match="artifact snapshot is immutable"):
        conn.execute(
            "UPDATE session SET artifact_json = ? WHERE session_id = 's1'",
            ('{"quiz_id":"replacement"}',),
        )
    assert get_session_artifact_json(conn, session_id="s1") == '{"quiz_id":"quiz-1"}'


def test_insert_answer_and_finalize(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    repo = upsert_repo(conn, canonical_path="/foo", display_name="foo")
    insert_session(conn, SessionRecord(
        session_id="s1", repo_id=repo.repo_id, commit_sha="abc",
        branch="main", mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="m", codegraph_version="v",
        generated_at=datetime.now(UTC).isoformat(),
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
        selected_choices=["b"],
    ))
    insert_topic_session(conn, TopicSessionRecord(
        session_id="s1", topic_id=topic_id, questions_count=1,
        topic_score=0.9375, topic_calibration=-0.25,
        floor_difficulty=2, cluster_files=["src/auth.py"], topic_accuracy=1.0,
    ))
    finalize_session(conn, session_id="s1", total_questions_shown=1,
                    overall_score=0.9375, overall_calibration=-0.25,
                    overall_accuracy=1.0)
    s = queries.recent_sessions(conn, repo_id=repo.repo_id, limit=20)[0]
    _, _, completed_at, overall_accuracy, calibration_score, _, _ = s
    assert completed_at is not None
    assert overall_accuracy == pytest.approx(1.0)
    assert calibration_score == pytest.approx(0.9375)
    answer = list_answers(conn, session_id="s1")[0]
    assert answer.selected_choices == ["b"]
    assert answer.answer_sequence == 1
    assert answer.shown_at == "2026-05-17T10:00:00Z"
    assert answer.answered_at == "2026-05-17T10:00:10Z"
    aggregates = conn.execute(
        "SELECT s.overall_accuracy, ts.topic_accuracy, ts.cluster_file_set_json "
        "FROM session s JOIN topic_session ts USING(session_id) "
        "WHERE s.session_id = 's1'"
    ).fetchone()
    assert aggregates[0] == pytest.approx(1.0)
    assert aggregates[1] == pytest.approx(1.0)
    assert json.loads(aggregates[2]) == ["src/auth.py"]
    finalize_session(
        conn, session_id="s1", total_questions_shown=99,
        overall_score=0.0, overall_calibration=1.0, overall_accuracy=0.0,
    )
    unchanged = conn.execute(
        "SELECT total_questions_shown, overall_score, overall_accuracy "
        "FROM session WHERE session_id = 's1'"
    ).fetchone()
    assert unchanged == pytest.approx((1, 0.9375, 1.0))


def test_current_question_persists_original_shown_time(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    repo = upsert_repo(conn, canonical_path="/foo", display_name="foo")
    insert_session(conn, SessionRecord(
        session_id="s1", repo_id=repo.repo_id, commit_sha="abc",
        branch="main", mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="m", codegraph_version="v",
        generated_at="2026-05-17T09:00:00Z",
    ))

    first = set_current_question(
        conn, session_id="s1", question_id="q1",
        shown_at="2026-05-17T10:00:00Z",
    )
    repeated = set_current_question(
        conn, session_id="s1", question_id="q1",
        shown_at="2026-05-17T10:00:30Z",
    )
    advanced = set_current_question(
        conn, session_id="s1", question_id="q2",
        shown_at="2026-05-17T10:01:00Z",
    )

    assert first is not None
    assert first.shown_at == "2026-05-17T10:00:00Z"
    assert repeated == first
    assert advanced is not None
    assert advanced.question_id == "q2"
    assert advanced.shown_at == "2026-05-17T10:01:00Z"
    assert get_current_question(conn, session_id="missing") is None

    finalize_session(
        conn, session_id="s1", total_questions_shown=0,
        overall_score=0.0, overall_calibration=0.0, overall_accuracy=0.0,
    )
    assert get_current_question(conn, session_id="s1") is None
    assert set_current_question(conn, session_id="s1", question_id="q3") is None


def test_repo_by_path_found_and_missing(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    repo = upsert_repo(conn, canonical_path="/foo", display_name="foo")
    assert queries.repo_by_path(conn, "/foo") == (repo.repo_id, "foo")
    assert queries.repo_by_path(conn, "/nope") is None


def test_prune_queries_delete_dependents(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    repo = upsert_repo(conn, canonical_path="/foo", display_name="foo")
    insert_session(conn, SessionRecord(
        session_id="old", repo_id=repo.repo_id, commit_sha="c",
        branch=None, mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="m", codegraph_version="v",
        generated_at="2020-01-01T00:00:00Z",
    ))
    finalize_session(conn, session_id="old", total_questions_shown=0,
                    overall_score=0.0, overall_calibration=0.0)
    ids = queries.completed_sessions_before(conn, cutoff_iso="2999-01-01T00:00:00")
    assert ids == ["old"]
    queries.delete_sessions(conn, ids)
    assert queries.recent_sessions(conn, repo_id=repo.repo_id, limit=20) == []
    # Empty list is a no-op, not an error.
    queries.delete_sessions(conn, [])


def test_latest_resumable_session_matches_exact_snapshot(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    repo = upsert_repo(conn, canonical_path="/foo", display_name="foo")
    insert_session(conn, SessionRecord(
        session_id="s1", repo_id=repo.repo_id, commit_sha="abc",
        branch="main", mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="m", codegraph_version="v",
        generated_at="2026-01-01T00:00:00Z", artifact_json='{"quiz_id":"q"}',
    ))
    set_current_question(conn, session_id="s1", question_id="q1")

    assert latest_resumable_session(
        conn,
        artifact_json='{"quiz_id":"q"}',
    ) == "s1"
    assert latest_resumable_session(
        conn,
        artifact_json='{"quiz_id":"other"}',
    ) is None


def test_abandoned_cleanup_preserves_completed_history(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    kept_repo = upsert_repo(conn, canonical_path="/kept", display_name="kept")
    insert_session(conn, SessionRecord(
        session_id="complete", repo_id=kept_repo.repo_id, commit_sha="c",
        branch=None, mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/kept.json", generator_model="m", codegraph_version="v",
        generated_at="2020-01-01T00:00:00Z",
    ))
    finalize_session(
        conn, session_id="complete", total_questions_shown=0,
        overall_score=0.0, overall_calibration=0.0, overall_accuracy=0.0,
    )

    abandoned_repo = upsert_repo(
        conn, canonical_path="/abandoned", display_name="abandoned",
    )
    insert_session(conn, SessionRecord(
        session_id="abandoned", repo_id=abandoned_repo.repo_id, commit_sha="c",
        branch=None, mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/abandoned.json", generator_model="m", codegraph_version="v",
        generated_at="2020-01-01T00:00:00Z",
    ))
    conn.execute(
        "UPDATE session SET started_at = NULL "
        "WHERE session_id = 'abandoned'"
    )
    conn.execute(
        "INSERT INTO topic(repo_id, stable_key, current_label) VALUES(?, 'orphan', 'orphan')",
        (abandoned_repo.repo_id,),
    )
    topic_id = conn.execute(
        "SELECT topic_id FROM topic WHERE repo_id = ?", (abandoned_repo.repo_id,)
    ).fetchone()[0]
    insert_answer(conn, AnswerRecord(
        session_id="abandoned", question_id="q1", topic_id=topic_id,
        question_type="mc", difficulty=1, is_drill=False, confidence=1,
        correctness=0.0, score=1.0, miscalibration_delta=0.0,
        shown_at="2020-01-01T00:00:00Z", answered_at="2020-01-01T00:00:01Z",
        selected_choices=["a"],
    ))

    abandoned_ids = queries.abandoned_sessions_before(
        conn, cutoff_iso="2021-01-01T00:00:00Z",
    )
    assert abandoned_ids == ["abandoned"]
    cleanup = queries.delete_sessions(conn, abandoned_ids)

    assert cleanup.topics_deleted == 1
    assert cleanup.repos_deleted == 1
    assert conn.execute(
        "SELECT session_id FROM session ORDER BY session_id"
    ).fetchall() == [("complete",)]
    assert conn.execute(
        "SELECT canonical_path FROM repo ORDER BY canonical_path"
    ).fetchall() == [("/kept",)]


def test_delete_sessions_rolls_back_all_dependents_on_failure(tmp_path: Path) -> None:
    conn = _conn(tmp_path)
    repo = upsert_repo(conn, canonical_path="/rollback", display_name="rollback")
    insert_session(conn, SessionRecord(
        session_id="protected", repo_id=repo.repo_id, commit_sha="c",
        branch=None, mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="m", codegraph_version="v",
        generated_at="2020-01-01T00:00:00Z",
    ))
    conn.execute(
        "INSERT INTO topic(repo_id, stable_key, current_label) VALUES(?, 'k', 'topic')",
        (repo.repo_id,),
    )
    topic_id = conn.execute("SELECT topic_id FROM topic").fetchone()[0]
    insert_answer(conn, AnswerRecord(
        session_id="protected", question_id="q1", topic_id=topic_id,
        question_type="mc", difficulty=1, is_drill=False, confidence=1,
        correctness=0.0, score=1.0, miscalibration_delta=0.0,
        shown_at="2020-01-01T00:00:00Z", answered_at="2020-01-01T00:00:01Z",
        selected_choices=["a"],
    ))
    conn.execute(
        "CREATE TRIGGER prevent_session_delete BEFORE DELETE ON session "
        "BEGIN SELECT RAISE(ABORT, 'injected delete failure'); END"
    )

    with pytest.raises(sqlite3.IntegrityError, match="injected delete failure"):
        queries.delete_sessions(conn, ["protected"])

    assert conn.execute(
        "SELECT session_id FROM session WHERE session_id = 'protected'"
    ).fetchone() == ("protected",)
    assert conn.execute(
        "SELECT question_id FROM answer WHERE session_id = 'protected'"
    ).fetchone() == ("q1",)
