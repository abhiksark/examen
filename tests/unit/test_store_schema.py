# tests/unit/test_store_schema.py
"""Tests for SQLite store schema and migrations."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from examen.results import load_session_artifact
from examen.store import schema
from examen.store.schema import SCHEMA_VERSION, open_db


def test_open_db_creates_file(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    conn = open_db(db_path)
    assert db_path.exists()
    cur = conn.execute("SELECT value FROM schema_meta WHERE key = 'schema_version'")
    assert cur.fetchone()[0] == str(SCHEMA_VERSION)
    conn.close()


def test_open_db_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    conn = open_db(db_path)
    conn.close()
    conn2 = open_db(db_path)
    cur = conn2.execute("SELECT value FROM schema_meta WHERE key = 'schema_version'")
    assert cur.fetchone()[0] == str(SCHEMA_VERSION)
    conn2.close()


def test_open_db_enables_wal(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    conn = open_db(db_path)
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    assert mode.lower() == "wal"
    conn.close()


def test_all_tables_exist(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    conn = open_db(db_path)
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    ).fetchall()
    names = {r[0] for r in rows}
    assert {"answer", "repo", "schema_meta", "session", "topic", "topic_session"} <= names
    conn.close()


def test_foreign_keys_enabled(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    conn = open_db(db_path)
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    conn.close()


def test_v1_database_migrates_to_v2_without_losing_history(tmp_path: Path) -> None:
    db_path = tmp_path / "history.db"
    v1_sql = (
        Path(__file__).parents[2]
        / "src/examen/store/migrations/v1_initial.sql"
    ).read_text(encoding="utf-8")
    legacy = sqlite3.connect(db_path)
    legacy.executescript(v1_sql)
    legacy.execute(
        "INSERT INTO repo(repo_id, canonical_path, display_name, first_seen_at) "
        "VALUES(1, '/repo', 'repo', '2026-01-01T00:00:00Z')"
    )
    legacy.execute(
        """
        INSERT INTO session(
            session_id, repo_id, commit_sha, mode_kind, mode_params_json,
            artifact_path, generator_model, codegraph_version, generated_at,
            started_at, completed_at, total_questions_shown, overall_score,
            overall_calibration
        ) VALUES(
            'legacy', 1, 'abc', 'diff', '{}', '/quiz.json', 'model', 'graph',
            '2026-01-01T00:00:00Z', '2026-01-01T00:01:00Z',
            '2026-01-01T00:02:00Z', 3, 0.75, -0.25
        )
        """
    )
    legacy.execute(
        "INSERT INTO topic(topic_id, repo_id, stable_key, current_label) "
        "VALUES(1, 1, 'key', 'topic')"
    )
    legacy.execute(
        """
        INSERT INTO topic_session(
            session_id, topic_id, questions_count, topic_score,
            topic_calibration, floor_difficulty, cluster_file_set_json
        ) VALUES('legacy', 1, 3, 0.75, -0.25, 2, '["src/example.py"]')
        """
    )
    legacy.executemany(
        """
        INSERT INTO answer(
            session_id, question_id, topic_id, question_type, difficulty,
            is_drill, confidence, correctness, score, miscalibration_delta,
            shown_at, answered_at
        ) VALUES('legacy', ?, 1, 'mc', 2, 0, 4, ?, 0.75, -0.25, ?, ?)
        """,
        [
            (
                "q2",
                0.0,
                "2026-01-01T00:01:11Z",
                "2026-01-01T00:01:20Z",
            ),
            (
                "q1",
                1.0,
                "2026-01-01T00:01:10Z",
                "2026-01-01T00:01:20Z",
            ),
            (
                "q3",
                1.0,
                "2026-01-01T00:01:12Z",
                "2026-01-01T00:01:21Z",
            ),
        ],
    )
    legacy.commit()
    legacy.close()

    conn = open_db(db_path)
    assert conn.execute(
        "SELECT value FROM schema_meta WHERE key = 'schema_version'"
    ).fetchone()[0] == "2"
    migrated = conn.execute(
        "SELECT session_id, overall_score, artifact_json, current_question_id, "
        "current_question_shown_at, overall_accuracy FROM session"
    ).fetchone()
    assert migrated == ("legacy", 0.75, None, None, None, None)
    migrated_answers = conn.execute(
        "SELECT question_id, selected_choices_json, answer_sequence FROM answer "
        "ORDER BY answer_sequence"
    ).fetchall()
    assert migrated_answers == [
        ("q1", None, 1),
        ("q2", None, 2),
        ("q3", None, 3),
    ]
    assert conn.execute("SELECT topic_accuracy FROM topic_session").fetchone()[0] is None

    session_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(session)").fetchall()
    }
    answer_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(answer)").fetchall()
    }
    topic_session_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(topic_session)").fetchall()
    }
    assert {
        "artifact_json",
        "current_question_id",
        "current_question_shown_at",
        "overall_accuracy",
    } <= session_columns
    assert "selected_choices_json" in answer_columns
    assert "answer_sequence" in answer_columns
    assert "topic_accuracy" in topic_session_columns
    artifact, artifact_error = load_session_artifact(conn, session_id="legacy")
    assert artifact is None
    assert artifact_error == "this legacy session predates immutable artifact snapshots"
    conn.close()


def test_concurrent_first_open_applies_each_migration_once(tmp_path: Path) -> None:
    db_path = tmp_path / "concurrent.db"
    workers = 8
    barrier = Barrier(workers, timeout=30)

    def open_and_read_version() -> int:
        barrier.wait()
        conn = open_db(db_path)
        try:
            return int(
                conn.execute(
                    "SELECT value FROM schema_meta WHERE key = 'schema_version'"
                ).fetchone()[0]
            )
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=workers) as executor:
        versions = list(executor.map(lambda _index: open_and_read_version(), range(workers)))

    assert versions == [SCHEMA_VERSION] * workers


def test_failed_upgrade_rolls_back_the_entire_first_open(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_path = tmp_path / "failed.db"
    real_apply = schema._apply_migration

    def fail_v2(conn: sqlite3.Connection, sql_filename: str) -> None:
        if sql_filename == "v2_session_snapshots.sql":
            raise RuntimeError("injected migration failure")
        real_apply(conn, sql_filename)

    monkeypatch.setattr(schema, "_apply_migration", fail_v2)
    with pytest.raises(RuntimeError, match="injected migration failure"):
        open_db(db_path)

    with sqlite3.connect(str(db_path)) as conn:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
    assert tables == []
