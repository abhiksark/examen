# tests/unit/test_cli_prune.py
"""Tests for examen prune and skill install."""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from examen.cli import main
from examen.store.repo import upsert_repo
from examen.store.schema import open_db
from examen.store.session import SessionRecord, finalize_session, insert_session


def test_prune_removes_old_sessions(tmp_path: Path) -> None:
    db = tmp_path / "h.db"
    conn = open_db(db)
    repo = upsert_repo(conn, canonical_path="/r", display_name="r")
    # Old session (a year ago)
    insert_session(conn, SessionRecord(
        session_id="old", repo_id=repo.repo_id, commit_sha="c",
        branch=None, mode_kind="diff", mode_params_json="{}",
        artifact_path="/q.json", generator_model="m", codegraph_version="v",
        generated_at="2025-05-17T10:00:00Z",
    ))
    finalize_session(conn, session_id="old", total_questions_shown=0,
                    overall_score=0.0, overall_calibration=0.0)
    conn.execute(
        "UPDATE session SET started_at = '2025-05-17T10:00:00Z' WHERE session_id = 'old'"
    )
    # An abandoned session from the same period is pruned as well.
    insert_session(conn, SessionRecord(
        session_id="abandoned", repo_id=repo.repo_id, commit_sha="c",
        branch=None, mode_kind="diff", mode_params_json="{}",
        artifact_path="/q.json", generator_model="m", codegraph_version="v",
        generated_at="2025-05-17T10:00:00Z",
    ))
    conn.execute(
        "UPDATE session SET started_at = '2025-05-17T10:00:00Z' "
        "WHERE session_id = 'abandoned'"
    )
    # Recent session (today)
    insert_session(conn, SessionRecord(
        session_id="new", repo_id=repo.repo_id, commit_sha="c",
        branch=None, mode_kind="diff", mode_params_json="{}",
        artifact_path="/q.json", generator_model="m", codegraph_version="v",
        generated_at="2026-05-17T10:00:00Z",
    ))
    finalize_session(conn, session_id="new", total_questions_shown=0,
                    overall_score=0.0, overall_calibration=0.0)
    conn.close()

    runner = CliRunner()
    result = runner.invoke(main, [
        "prune", "--history-db", str(db), "--older-than", "6mo", "--yes",
    ])
    assert result.exit_code == 0, result.output

    conn = open_db(db)
    remaining = {r[0] for r in conn.execute("SELECT session_id FROM session").fetchall()}
    conn.close()
    assert remaining == {"new"}


def test_skill_install_copies_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`examen skill install --dest` copies skill/ to a destination directory."""
    src_skill = tmp_path / "src_skill"
    (src_skill / "prompts").mkdir(parents=True)
    (src_skill / "SKILL.md").write_text("# skill")
    (src_skill / "prompts" / "p.md").write_text("# prompt")

    monkeypatch.setenv("EXAMEN_SKILL_SOURCE", str(src_skill))

    dest = tmp_path / "claude-skills"
    runner = CliRunner()
    result = runner.invoke(main, ["skill", "install", "--dest", str(dest), "--yes"])
    assert result.exit_code == 0, result.output
    assert (dest / "examen" / "SKILL.md").exists()
    assert (dest / "examen" / "prompts" / "p.md").exists()
