# tests/unit/test_cli_serve_latest.py
"""CLI resolution of the latest quiz when artifact arg is omitted."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner

from examen.cli import main


def test_serve_without_artifact_uses_latest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    quizzes = tmp_path / ".examen" / "quizzes"
    quizzes.mkdir(parents=True)
    quiz = quizzes / "quiz-latest.json"
    # File only needs to exist for discovery; uvicorn/build_app are mocked.
    quiz.write_text("{}", encoding="utf-8")

    fake_app = MagicMock()
    with (
        patch("examen.cli.build_app", return_value=fake_app) as build,
        patch("examen.cli.uvicorn.run") as run,
    ):
        result = CliRunner().invoke(
            main,
            ["serve", "--no-browser", "--history-db", str(tmp_path / "h.db")],
        )
    assert result.exit_code == 0, result.output
    assert "Using latest quiz" in result.output
    build.assert_called_once()
    assert build.call_args.kwargs["artifact_path"] == quiz
    run.assert_called_once()


def test_serve_without_artifact_errors_when_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    result = CliRunner().invoke(
        main,
        ["serve", "--no-browser", "--history-db", str(tmp_path / "h.db")],
    )
    assert result.exit_code == 1
    assert "No quiz" in result.output
