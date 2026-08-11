# tests/unit/test_cli_revise.py
"""Tests for `examen revise`: the weakest-topics query and command synthesis."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from click.testing import CliRunner

from examen.cli import _calib_flag, _suggest_generate_command, main
from examen.store import queries
from examen.store.repo import upsert_repo
from examen.store.schema import open_db
from examen.store.session import SessionRecord, finalize_session, insert_session


def _seed_topic_session(
    conn: sqlite3.Connection,
    *,
    repo_id: int,
    session_id: str,
    generated_at: str,
    attempt_at: str | None = None,
    label: str,
    accuracy: float,
    calibration: float,
    files: list[str],
) -> None:
    """Insert one completed session carrying one topic_session row."""
    insert_session(conn, SessionRecord(
        session_id=session_id, repo_id=repo_id, commit_sha="c",
        branch=None, mode_kind="repo", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="m", codegraph_version="v",
        generated_at=generated_at,
    ))
    finalize_session(conn, session_id=session_id, total_questions_shown=2,
                     overall_score=0.9, overall_calibration=calibration,
                     overall_accuracy=accuracy)
    if attempt_at is not None:
        conn.execute(
            "UPDATE session SET started_at = ?, completed_at = ? WHERE session_id = ?",
            (attempt_at, attempt_at, session_id),
        )
    conn.execute(
        "INSERT OR IGNORE INTO topic(repo_id, stable_key, current_label) "
        "VALUES(?, ?, ?)",
        (repo_id, label, label),
    )
    topic_id = conn.execute(
        "SELECT topic_id FROM topic WHERE repo_id = ? AND stable_key = ?",
        (repo_id, label),
    ).fetchone()[0]
    conn.execute(
        "INSERT INTO topic_session(session_id, topic_id, questions_count, "
        "topic_score, topic_calibration, floor_difficulty, cluster_file_set_json, "
        "topic_accuracy) VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
        (session_id, topic_id, 2, 0.9, calibration, None, json.dumps(files), accuracy),
    )


# --- pure helpers -----------------------------------------------------------

def test_suggest_command_narrows_to_common_dir() -> None:
    cmd = _suggest_generate_command(
        ["src/auth/session.py", "src/auth/middleware.py"], None
    )
    assert cmd == "/examen:generate-path src/auth"


def test_suggest_command_falls_back_to_repo_when_spread() -> None:
    cmd = _suggest_generate_command(["auth.py", "billing.py"], None)
    assert cmd == "/examen:generate-repo"


def test_suggest_command_passes_through_questions() -> None:
    cmd = _suggest_generate_command(["src/api/users.py"], 8)
    assert cmd == "/examen:generate-path src/api --questions 8"


def test_calib_flag_signs() -> None:
    assert "confidently wrong" in _calib_flag(0.3)   # overconfident
    assert _calib_flag(0.0) == ""                     # well calibrated
    assert "knew more" in _calib_flag(-0.3)           # underconfident


# --- query ------------------------------------------------------------------

def test_weakest_topics_ranks_by_accuracy_and_uses_latest(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "h.db")
    repo = upsert_repo(conn, canonical_path="/proj", display_name="proj")

    _seed_topic_session(
        conn, repo_id=repo.repo_id, session_id="s1",
        generated_at="2026-01-01T00:00:00", label="src/billing",
        accuracy=0.6, calibration=0.0, files=["src/billing/a.py"],
    )
    # Older, low score for auth...
    _seed_topic_session(
        conn, repo_id=repo.repo_id, session_id="s2",
        generated_at="2026-01-01T00:00:00", attempt_at="2026-02-01T00:00:00Z",
        label="src/auth",
        accuracy=0.1, calibration=0.3, files=["src/auth/a.py"],
    )
    # ...then a newer auth session where the user improved — latest must win.
    _seed_topic_session(
        conn, repo_id=repo.repo_id, session_id="s3",
        generated_at="2026-01-01T00:00:00", attempt_at="2026-03-01T00:00:00Z",
        label="src/auth",
        accuracy=0.5, calibration=0.0, files=["src/auth/a.py"],
    )

    weak = queries.weakest_topics(conn, repo_id=repo.repo_id, limit=3)
    labels = [w[0] for w in weak]
    accuracies = [w[1] for w in weak]
    assert labels == ["src/auth", "src/billing"]  # 0.5 then 0.6, ascending
    assert accuracies[0] == 0.5  # latest auth session, not the older 0.1


def test_topic_queries_ignore_unfinished_partial_aggregates(tmp_path: Path) -> None:
    """A legacy crash between aggregate writes and finalization is not history."""
    conn = open_db(tmp_path / "h.db")
    repo = upsert_repo(conn, canonical_path="/proj", display_name="proj")
    _seed_topic_session(
        conn,
        repo_id=repo.repo_id,
        session_id="complete",
        generated_at="2026-01-01T00:00:00Z",
        attempt_at="2026-02-01T00:00:00Z",
        label="src/auth",
        accuracy=0.7,
        calibration=0.0,
        files=["src/auth/a.py"],
    )
    topic_id = conn.execute(
        "SELECT topic_id FROM topic WHERE repo_id = ? AND current_label = 'src/auth'",
        (repo.repo_id,),
    ).fetchone()[0]
    insert_session(conn, SessionRecord(
        session_id="unfinished", repo_id=repo.repo_id, commit_sha="c",
        branch=None, mode_kind="repo", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="m", codegraph_version="v",
        generated_at="2026-03-01T00:00:00Z",
    ))
    conn.execute(
        "INSERT INTO topic_session(session_id, topic_id, questions_count, "
        "topic_score, topic_calibration, floor_difficulty, cluster_file_set_json, "
        "topic_accuracy) VALUES('unfinished', ?, 1, 0.1, 0.4, NULL, '[]', 0.1)",
        (topic_id,),
    )

    weak = queries.weakest_topics(conn, repo_id=repo.repo_id, limit=3)
    trend = queries.score_trend(
        conn,
        repo_id=repo.repo_id,
        topic_label="src/auth",
    )

    assert weak[0][1] == 0.7
    assert [accuracy for _attempt_at, accuracy in trend] == [0.7]


def test_topic_queries_default_missing_completed_accuracy_to_zero(tmp_path: Path) -> None:
    db = tmp_path / "h.db"
    conn = open_db(db)
    repo = upsert_repo(conn, canonical_path="/proj", display_name="proj")
    _seed_topic_session(
        conn,
        repo_id=repo.repo_id,
        session_id="legacy-empty",
        generated_at="2026-01-01T00:00:00Z",
        label="src/auth",
        accuracy=0.7,
        calibration=0.0,
        files=["src/auth/a.py"],
    )
    conn.execute(
        "UPDATE topic_session SET topic_accuracy = NULL "
        "WHERE session_id = 'legacy-empty'"
    )

    weak = queries.weakest_topics(conn, repo_id=repo.repo_id, limit=3)
    trend = queries.score_trend(
        conn,
        repo_id=repo.repo_id,
        topic_label="src/auth",
    )
    conn.close()

    assert weak[0][1] == 0.0
    assert [accuracy for _attempt_at, accuracy in trend] == [0.0]
    result = CliRunner().invoke(
        main,
        ["revise", "--history-db", str(db), "--repo", "/proj"],
    )
    assert result.exit_code == 0, result.output
    assert "0.00  src/auth" in result.output


# --- end-to-end command -----------------------------------------------------

def test_revise_prints_topics_and_command(tmp_path: Path) -> None:
    db = tmp_path / "h.db"
    conn = open_db(db)
    repo = upsert_repo(conn, canonical_path="/proj", display_name="proj")
    _seed_topic_session(
        conn, repo_id=repo.repo_id, session_id="s1",
        generated_at=datetime.now(UTC).isoformat(), label="src/auth",
        accuracy=0.2, calibration=0.3, files=["src/auth/session.py"],
    )
    conn.close()

    result = CliRunner().invoke(
        main, ["revise", "--history-db", str(db), "--repo", "/proj"]
    )
    assert result.exit_code == 0
    assert "src/auth" in result.output
    assert "/examen:generate-path src/auth" in result.output
    assert "confidently wrong" in result.output  # calibration 0.3 -> overconfident


def test_revise_defaults_to_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``examen revise`` with no --repo uses the current directory."""
    monkeypatch.chdir(tmp_path)
    db = tmp_path / "h.db"
    conn = open_db(db)
    repo = upsert_repo(conn, canonical_path=str(tmp_path.resolve()), display_name="here")
    _seed_topic_session(
        conn, repo_id=repo.repo_id, session_id="s1",
        generated_at="2026-01-01T00:00:00Z", label="auth",
        accuracy=0.4, calibration=0.2, files=["src/auth/a.py"],
    )
    conn.close()
    result = CliRunner().invoke(main, ["revise", "--history-db", str(db)])
    assert result.exit_code == 0, result.output
    assert "auth" in result.output
    assert "/examen:generate-path" in result.output


def test_revise_no_history_is_friendly(tmp_path: Path) -> None:
    db = tmp_path / "h.db"
    open_db(db).close()
    result = CliRunner().invoke(
        main, ["revise", "--history-db", str(db), "--repo", "/nope"]
    )
    assert result.exit_code == 0
    assert "No history" in result.output
