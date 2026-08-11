# src/examen/gitmeta.py
"""Local git metadata for quiz staleness warnings (no network)."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GitSnapshot:
    """Point-in-time view of a working tree."""

    head: str | None
    dirty: bool
    available: bool


def _run_git(repo: Path, *args: str) -> str | None:
    try:
        completed = subprocess.run(
            ["git", "-C", str(repo), *args],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def read_git_snapshot(repo: Path | None = None) -> GitSnapshot:
    """Read HEAD sha and dirty flag from a local checkout.

    Returns ``available=False`` when git is missing or the path is not a repo.
    """
    root = (repo if repo is not None else Path.cwd()).resolve()
    head = _run_git(root, "rev-parse", "HEAD")
    if head is None:
        return GitSnapshot(head=None, dirty=False, available=False)
    status = _run_git(root, "status", "--porcelain")
    if status is None:
        return GitSnapshot(head=head, dirty=False, available=True)
    return GitSnapshot(head=head, dirty=bool(status), available=True)


def staleness_messages(
    *,
    artifact_commit: str,
    artifact_dirty: bool,
    snapshot: GitSnapshot,
) -> list[str]:
    """Human-readable warnings when the working tree has moved past the quiz.

    Non-blocking product copy: empty list means no warning.
    """
    if not snapshot.available or not artifact_commit:
        return []
    messages: list[str] = []
    # Compare full sha or unique prefix (artifacts may store short shas).
    head = snapshot.head or ""
    commit = artifact_commit.strip()
    same_commit = (
        head == commit
        or (len(commit) >= 7 and head.startswith(commit))
        or (len(head) >= 7 and commit.startswith(head))
    )
    if not same_commit:
        short_art = commit[:7] if len(commit) >= 7 else commit
        short_head = head[:7] if len(head) >= 7 else head
        messages.append(
            f"This quiz was generated at commit {short_art}; HEAD is {short_head}. "
            "Code may have changed — regenerate after meaningful edits."
        )
    if snapshot.dirty and not artifact_dirty:
        messages.append(
            "Working tree has uncommitted changes that the quiz does not include."
        )
    return messages
