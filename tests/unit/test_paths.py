# tests/unit/test_paths.py
"""Tests for repo path resolution and quiz discovery."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from examen.paths import QuizNotFoundError, find_latest_quiz, resolve_repo_path


def test_resolve_repo_path_none_is_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    assert resolve_repo_path(None) == str(tmp_path.resolve())
    assert resolve_repo_path(".") == str(tmp_path.resolve())


def test_resolve_repo_path_relative(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    sub = tmp_path / "proj"
    sub.mkdir()
    assert resolve_repo_path("proj") == str(sub.resolve())


def test_find_latest_quiz_conventional_layout(tmp_path: Path) -> None:
    quizzes = tmp_path / ".examen" / "quizzes"
    quizzes.mkdir(parents=True)
    older = quizzes / "quiz-aaa.json"
    newer = quizzes / "quiz-bbb.json"
    older.write_text("{}", encoding="utf-8")
    time.sleep(0.02)
    newer.write_text("{}", encoding="utf-8")
    assert find_latest_quiz(tmp_path) == newer


def test_find_latest_quiz_quiz_dir(tmp_path: Path) -> None:
    d = tmp_path / "custom"
    d.mkdir()
    q = d / "quiz-one.json"
    q.write_text("{}", encoding="utf-8")
    assert find_latest_quiz(quiz_dir=d) == q


def test_find_latest_quiz_missing(tmp_path: Path) -> None:
    with pytest.raises(QuizNotFoundError, match="No quiz"):
        find_latest_quiz(tmp_path)
