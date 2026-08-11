# src/examen/paths.py
"""Filesystem helpers for CLI product surfaces (repo paths, quiz discovery)."""

from __future__ import annotations

from pathlib import Path


class QuizNotFoundError(FileNotFoundError):
    """No quiz artifact matched the discovery rules."""


def resolve_repo_path(path: str | Path | None = None) -> str:
    """Return an absolute canonical path for history/trend/revise lookups.

    ``None`` and ``"."`` resolve to the process cwd. Relative paths are resolved
    against cwd. Absolute paths are normalized with ``resolve()``.
    """
    if path is None:
        return str(Path.cwd().resolve())
    return str(Path(path).expanduser().resolve())


def find_latest_quiz(
    root: Path | None = None,
    *,
    quiz_dir: Path | None = None,
) -> Path:
    """Return the newest quiz JSON under a repo's ``.examen/quizzes/``.

    Args:
        root: Repository root to search (default: cwd). Ignored when
            ``quiz_dir`` is set.
        quiz_dir: Explicit quizzes directory. When set, only this directory is
            scanned (no recursion).

    Raises:
        QuizNotFoundError: no matching ``quiz-*.json`` files.
    """
    if quiz_dir is not None:
        directory = Path(quiz_dir).expanduser().resolve()
        if not directory.is_dir():
            raise QuizNotFoundError(f"Quiz directory not found: {directory}")
        candidates = sorted(
            directory.glob("quiz-*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
    else:
        base = (root if root is not None else Path.cwd()).expanduser().resolve()
        # Prefer the conventional layout; fall back to a shallow recursive search
        # so monorepo subdirs still work without a flag.
        conventional = base / ".examen" / "quizzes"
        if conventional.is_dir():
            candidates = sorted(
                conventional.glob("quiz-*.json"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
        else:
            candidates = sorted(
                base.glob("**/.examen/quizzes/quiz-*.json"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
    if not candidates:
        hint = (
            str(quiz_dir)
            if quiz_dir is not None
            else str((root or Path.cwd()) / ".examen" / "quizzes")
        )
        raise QuizNotFoundError(
            f"No quiz-*.json found under {hint}. "
            "Generate one with /examen:generate-diff in Claude Code, "
            "or pass a path: examen serve path/to/quiz.json"
        )
    return candidates[0]
