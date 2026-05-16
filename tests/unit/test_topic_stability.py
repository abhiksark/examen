# tests/unit/test_topic_stability.py
"""Tests for topic stability (Jaccard matching across sessions)."""

import json
import sqlite3
from pathlib import Path

from examen.store.repo import upsert_repo
from examen.store.schema import open_db
from examen.store.topic import JACCARD_THRESHOLD, resolve_topic


def _seed_topic_session(conn: sqlite3.Connection, topic_id: int, files: list[str]) -> None:
    """Insert a minimal session + topic_session row for matching tests."""
    conn.execute(
        "INSERT INTO session(session_id, repo_id, commit_sha, mode_kind, mode_params_json, "
        "artifact_path, generator_model, codegraph_version, generated_at) "
        "VALUES('seed', 1, 'c', 'diff', '{}', '/q.json', 'm', 'v', '2026-05-01T00:00:00Z')"
    )
    conn.execute(
        "INSERT INTO topic_session(session_id, topic_id, questions_count, "
        "topic_score, topic_calibration, floor_difficulty, cluster_file_set_json) "
        "VALUES(?, ?, 0, 0.0, 0.0, NULL, ?)",
        ("seed", topic_id, json.dumps(files)),
    )


def test_new_topic_when_repo_is_empty(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "h.db")
    repo = upsert_repo(conn, canonical_path="/r", display_name="r")
    tid, was_new = resolve_topic(
        conn, repo_id=repo.repo_id, label="auth",
        files=["src/auth/session.py", "src/auth/middleware.py"],
    )
    assert was_new is True
    assert tid > 0


def test_identical_file_set_inherits(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "h.db")
    repo = upsert_repo(conn, canonical_path="/r", display_name="r")
    files = ["src/auth/session.py", "src/auth/middleware.py"]
    tid1, _ = resolve_topic(conn, repo_id=repo.repo_id, label="auth", files=files)
    tid2, was_new = resolve_topic(conn, repo_id=repo.repo_id, label="auth", files=files)
    assert tid1 == tid2
    assert was_new is False


def test_partial_overlap_above_threshold_inherits(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "h.db")
    repo = upsert_repo(conn, canonical_path="/r", display_name="r")
    tid1, _ = resolve_topic(
        conn, repo_id=repo.repo_id, label="auth",
        files=["a.py", "b.py", "c.py", "d.py", "e.py"],
    )
    _seed_topic_session(conn, tid1, ["a.py", "b.py", "c.py", "d.py", "e.py"])
    # 4/5 overlap = 0.8 > 0.6
    tid2, was_new = resolve_topic(
        conn, repo_id=repo.repo_id, label="auth",
        files=["a.py", "b.py", "c.py", "d.py", "new.py"],
    )
    assert tid1 == tid2
    assert was_new is False


def test_low_overlap_creates_new_topic(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "h.db")
    repo = upsert_repo(conn, canonical_path="/r", display_name="r")
    tid1, _ = resolve_topic(conn, repo_id=repo.repo_id, label="auth",
                             files=["a.py", "b.py"])
    _seed_topic_session(conn, tid1, ["a.py", "b.py"])
    tid2, was_new = resolve_topic(conn, repo_id=repo.repo_id, label="other",
                                   files=["x.py", "y.py"])
    assert tid1 != tid2
    assert was_new is True


def test_topic_isolated_per_repo(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "h.db")
    r1 = upsert_repo(conn, canonical_path="/r1", display_name="r1")
    r2 = upsert_repo(conn, canonical_path="/r2", display_name="r2")
    files = ["src/auth/session.py"]
    tid1, _ = resolve_topic(conn, repo_id=r1.repo_id, label="auth", files=files)
    tid2, was_new = resolve_topic(conn, repo_id=r2.repo_id, label="auth", files=files)
    assert tid1 != tid2
    assert was_new is True
