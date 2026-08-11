# tests/unit/test_skill_install.py
"""Multi-agent skill install helpers."""

from __future__ import annotations

from pathlib import Path

import pytest

from examen.skill_install import (
    install_skill_bundle,
    resolve_targets,
    skill_status_lines,
)


def test_resolve_targets_all() -> None:
    assert resolve_targets("all") == ["claude", "codex", "grok"]


def test_resolve_targets_subset() -> None:
    assert resolve_targets("codex,grok") == ["codex", "grok"]


def test_resolve_targets_unknown() -> None:
    with pytest.raises(ValueError, match="Unknown"):
        resolve_targets("cursor")


def test_install_skill_bundle_multi(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    src = tmp_path / "src"
    src.mkdir()
    (src / "SKILL.md").write_text("# examen\n", encoding="utf-8")

    claude = tmp_path / "claude" / "skills"
    codex = tmp_path / "codex" / "skills"
    grok = tmp_path / "grok" / "skills"
    monkeypatch.setitem(
        __import__("examen.skill_install", fromlist=["AGENT_SKILL_PARENTS"]).AGENT_SKILL_PARENTS,
        "claude",
        claude,
    )
    # Patch the module dict used by install_skill_bundle
    import examen.skill_install as si

    monkeypatch.setitem(si.AGENT_SKILL_PARENTS, "claude", claude)
    monkeypatch.setitem(si.AGENT_SKILL_PARENTS, "codex", codex)
    monkeypatch.setitem(si.AGENT_SKILL_PARENTS, "grok", grok)

    results = install_skill_bundle(
        targets=["claude", "codex", "grok"],
        source=src,
        force=True,
    )
    assert all(r.status == "installed" for r in results)
    assert (claude / "examen" / "SKILL.md").is_file()
    assert (codex / "examen" / "SKILL.md").is_file()
    assert (grok / "examen" / "SKILL.md").is_file()


def test_install_skips_on_decline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    import examen.skill_install as si

    src = tmp_path / "src"
    src.mkdir()
    (src / "SKILL.md").write_text("# x\n", encoding="utf-8")
    parent = tmp_path / "skills"
    dest = parent / "examen"
    dest.mkdir(parents=True)
    (dest / "SKILL.md").write_text("old", encoding="utf-8")
    monkeypatch.setitem(si.AGENT_SKILL_PARENTS, "claude", parent)

    results = install_skill_bundle(
        targets=["claude"],
        source=src,
        force=False,
        confirm_overwrite=lambda _p: False,
    )
    assert results[0].status == "skipped"
    assert (dest / "SKILL.md").read_text(encoding="utf-8") == "old"


def test_skill_status_lines(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import examen.skill_install as si

    for name in ("claude", "codex", "grok"):
        monkeypatch.setitem(si.AGENT_SKILL_PARENTS, name, tmp_path / name)
    (tmp_path / "claude" / "examen").mkdir(parents=True)
    (tmp_path / "claude" / "examen" / "SKILL.md").write_text("x", encoding="utf-8")
    rows = skill_status_lines()
    by_name = {n: ok for n, _p, ok in rows}
    assert by_name["claude"] is True
    assert by_name["codex"] is False
