# src/examen/skill_install.py
"""Install the examen generator skill for multiple coding agents."""

from __future__ import annotations

import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

# User-level skill parents (destination is <parent>/examen).
# Grok also reads ~/.claude/skills (compat), but we still install under
# ~/.grok/skills so Grok-native discovery and slash menus work offline of Claude.
AGENT_SKILL_PARENTS: dict[str, Path] = {
    "claude": Path.home() / ".claude" / "skills",
    "codex": Path.home() / ".codex" / "skills",
    "grok": Path.home() / ".grok" / "skills",
}

ALL_TARGETS = tuple(AGENT_SKILL_PARENTS.keys())


@dataclass(frozen=True)
class InstallResult:
    """Outcome of installing the skill for one agent target."""

    target: str
    path: Path
    status: str  # installed | overwritten | skipped | missing_source
    detail: str = ""


def skill_source() -> Path | None:
    """Locate the skill bundle to install, or None if it can't be found.

    Order: explicit override, packaged copy (examen/_skill in a wheel), then
    the repo-root source tree (editable checkout).
    """
    override = os.environ.get("EXAMEN_SKILL_SOURCE")
    if override:
        return Path(override)
    packaged = Path(__file__).resolve().parent / "_skill"
    if packaged.is_dir():
        return packaged
    repo_skill = Path(__file__).resolve().parents[2] / "skill" / "examen"
    if repo_skill.is_dir():
        return repo_skill
    return None


def resolve_targets(spec: str) -> list[str]:
    """Parse ``all`` or a comma-separated target list into known agent keys."""
    raw = (spec or "all").strip().lower()
    if raw in {"all", "*"}:
        return list(ALL_TARGETS)
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    unknown = [p for p in parts if p not in AGENT_SKILL_PARENTS]
    if unknown:
        raise ValueError(
            f"Unknown skill target(s): {', '.join(unknown)}. "
            f"Choose from: {', '.join(ALL_TARGETS)}, or all"
        )
    seen: set[str] = set()
    out: list[str] = []
    for part in parts:
        if part not in seen:
            seen.add(part)
            out.append(part)
    return out


def install_skill_bundle(
    *,
    targets: list[str],
    source: Path | None = None,
    force: bool = False,
    confirm_overwrite: Callable[[Path], bool] | None = None,
) -> list[InstallResult]:
    """Copy the skill bundle to each agent skill directory.

    When a destination already exists:
    - ``force=True`` overwrites without asking
    - else ``confirm_overwrite(path)`` is called if provided; False skips
    - if neither force nor confirm_overwrite, overwrites (non-interactive default)
    """
    src = source if source is not None else skill_source()
    if src is None or not src.exists():
        return [
            InstallResult(
                target=target,
                path=AGENT_SKILL_PARENTS[target] / "examen",
                status="missing_source",
                detail="Skill bundle not found",
            )
            for target in targets
        ]

    results: list[InstallResult] = []
    for target in targets:
        parent = AGENT_SKILL_PARENTS[target]
        dest = parent / "examen"
        if dest.exists():
            if force:
                shutil.rmtree(dest)
                status = "overwritten"
            elif confirm_overwrite is not None:
                if not confirm_overwrite(dest):
                    results.append(
                        InstallResult(
                            target=target,
                            path=dest,
                            status="skipped",
                            detail="user declined overwrite",
                        )
                    )
                    continue
                shutil.rmtree(dest)
                status = "overwritten"
            else:
                shutil.rmtree(dest)
                status = "overwritten"
        else:
            status = "installed"
        parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dest)
        results.append(InstallResult(target=target, path=dest, status=status))
    return results


def skill_status_lines() -> list[tuple[str, Path, bool]]:
    """Return (target, path, has_skill_md) for doctor display."""
    rows: list[tuple[str, Path, bool]] = []
    for name, parent in AGENT_SKILL_PARENTS.items():
        path = parent / "examen"
        rows.append((name, path, (path / "SKILL.md").is_file()))
    return rows
