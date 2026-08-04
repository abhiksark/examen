# tests/unit/test_cli_history.py
"""Tests for examen history and trend CLI commands."""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from examen.cli import main
from examen.store.repo import upsert_repo
from examen.store.schema import open_db
from examen.store.session import SessionRecord, finalize_session, insert_session


def _seed(db_path: Path) -> None:
    conn = open_db(db_path)
    repo = upsert_repo(conn, canonical_path="/foo", display_name="foo")
    insert_session(conn, SessionRecord(
        session_id="s1", repo_id=repo.repo_id, commit_sha="abc1234",
        branch="main", mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="claude-opus-4-7",
        codegraph_version="2.3.3", generated_at="2026-05-17T10:00:00Z",
    ))
    finalize_session(conn, session_id="s1", total_questions_shown=5,
                    overall_score=0.71, overall_calibration=0.05,
                    overall_accuracy=0.62)
    conn.close()


def test_history_lists_sessions(tmp_path: Path) -> None:
    db = tmp_path / "h.db"
    _seed(db)
    runner = CliRunner()
    result = runner.invoke(main, ["history", "--history-db", str(db)])
    assert result.exit_code == 0, result.output
    assert "s1" in result.output
    assert "accuracy=0.62" in result.output
    assert "calibration=0.71" in result.output
    assert "bias=+0.05" in result.output
    assert "foo" in result.output


def test_history_filters_by_repo(tmp_path: Path) -> None:
    db = tmp_path / "h.db"
    _seed(db)
    runner = CliRunner()
    result = runner.invoke(main, [
        "history", "--history-db", str(db), "--repo", "/foo",
    ])
    assert result.exit_code == 0
    assert "s1" in result.output

    result2 = runner.invoke(main, [
        "history", "--history-db", str(db), "--repo", "/other",
    ])
    assert result2.exit_code == 0
    assert "No sessions" in result2.output


def test_trend_emits_ascii(tmp_path: Path) -> None:
    db = tmp_path / "h.db"
    _seed(db)
    runner = CliRunner()
    result = runner.invoke(main, [
        "trend", "--history-db", str(db), "--repo", "/foo",
    ])
    assert result.exit_code == 0
    assert "0.62" in result.output


def test_trend_defaults_missing_completed_accuracy_to_zero(tmp_path: Path) -> None:
    db = tmp_path / "h.db"
    _seed(db)
    conn = open_db(db)
    conn.execute("UPDATE session SET overall_accuracy = NULL WHERE session_id = 's1'")
    conn.close()

    result = CliRunner().invoke(
        main,
        ["trend", "--history-db", str(db), "--repo", "/foo"],
    )

    assert result.exit_code == 0, result.output
    assert "0.00" in result.output


def test_trend_orders_retakes_by_attempt_time_not_artifact_time(tmp_path: Path) -> None:
    """Regenerating nothing must not collapse later attempts into the old time."""
    db = tmp_path / "h.db"
    _seed(db)
    conn = open_db(db)
    repo_id = conn.execute(
        "SELECT repo_id FROM repo WHERE canonical_path = '/foo'"
    ).fetchone()[0]
    insert_session(conn, SessionRecord(
        session_id="s2", repo_id=repo_id, commit_sha="abc1234",
        branch="main", mode_kind="diff", mode_params_json="{}",
        artifact_path="/tmp/q.json", generator_model="claude-opus-4-7",
        codegraph_version="2.3.3", generated_at="2026-05-17T10:00:00Z",
    ))
    finalize_session(
        conn,
        session_id="s2",
        total_questions_shown=5,
        overall_score=0.81,
        overall_calibration=0.02,
        overall_accuracy=0.91,
    )
    conn.execute(
        "UPDATE session SET completed_at = CASE session_id "
        "WHEN 's1' THEN '2026-05-18T10:00:00Z' "
        "WHEN 's2' THEN '2026-05-19T10:00:00Z' END "
        "WHERE session_id IN ('s1', 's2')"
    )
    conn.close()

    result = CliRunner().invoke(main, [
        "trend", "--history-db", str(db), "--repo", "/foo",
    ])

    assert result.exit_code == 0, result.output
    assert result.output.index("0.62") < result.output.index("0.91")
