# tests/unit/test_gitmeta.py
"""Tests for git staleness messaging."""

from __future__ import annotations

from examen.gitmeta import GitSnapshot, staleness_messages


def test_staleness_commit_mismatch() -> None:
    msgs = staleness_messages(
        artifact_commit="aaaaaaaa",
        artifact_dirty=False,
        snapshot=GitSnapshot(head="bbbbbbbb", dirty=False, available=True),
    )
    assert len(msgs) == 1
    assert "aaaaaaaa"[:7] in msgs[0]
    assert "bbbbbbb" in msgs[0]


def test_staleness_prefix_match_ok() -> None:
    msgs = staleness_messages(
        artifact_commit="abc1234",
        artifact_dirty=False,
        snapshot=GitSnapshot(
            head="abc1234deadbeef", dirty=False, available=True,
        ),
    )
    assert msgs == []


def test_staleness_dirty_tree() -> None:
    msgs = staleness_messages(
        artifact_commit="abc1234deadbeef",
        artifact_dirty=False,
        snapshot=GitSnapshot(
            head="abc1234deadbeef", dirty=True, available=True,
        ),
    )
    assert any("uncommitted" in m for m in msgs)


def test_staleness_unavailable_silent() -> None:
    msgs = staleness_messages(
        artifact_commit="abc",
        artifact_dirty=False,
        snapshot=GitSnapshot(head=None, dirty=False, available=False),
    )
    assert msgs == []
