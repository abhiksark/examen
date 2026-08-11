# src/examen/doctor.py
"""Environment checks for the post-merge quiz ritual (local only)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from examen import __version__


@dataclass(frozen=True)
class CheckResult:
    """One doctor line item."""

    name: str
    ok: bool
    detail: str
    fix: str | None = None


def check_python() -> CheckResult:
    major, minor = sys.version_info[:2]
    ok = (major, minor) >= (3, 11)
    return CheckResult(
        name="python",
        ok=ok,
        detail=f"{major}.{minor}.{sys.version_info[2]}",
        fix=None if ok else "Install Python 3.11 or newer.",
    )


def check_examen_version() -> CheckResult:
    return CheckResult(
        name="examen",
        ok=True,
        detail=__version__,
    )


def check_skill_install(skill_dir: Path | None = None) -> CheckResult:
    """Verify at least one agent skill install (or an explicit path) is present.

    When ``skill_dir`` is set, check only that directory (tests / power users).
    Otherwise require SKILL.md under any of claude/codex/grok user skill paths.
    """
    if skill_dir is not None:
        path = skill_dir
        skill_md = path / "SKILL.md"
        nested = path / "examen" / "SKILL.md"
        if skill_md.is_file():
            return CheckResult(name="skill", ok=True, detail=str(path))
        if nested.is_file():
            return CheckResult(
                name="skill",
                ok=False,
                detail=f"nested install at {path / 'examen'}",
                fix=(
                    "Skill is nested one level too deep (often from "
                    "`examen skill install --dest ~/.claude/skills/examen`). "
                    "Run: examen skill install --yes"
                ),
            )
        return CheckResult(
            name="skill",
            ok=False,
            detail=f"missing {skill_md}",
            fix="Run: examen skill install",
        )

    from examen.skill_install import skill_status_lines

    rows = skill_status_lines()
    present = [f"{name}={path}" for name, path, ok in rows if ok]
    missing = [name for name, _path, ok in rows if not ok]
    if present:
        detail = "; ".join(present)
        if missing:
            detail += f" (not installed: {', '.join(missing)})"
        return CheckResult(
            name="skill",
            ok=True,
            detail=detail,
            fix=(
                f"Optional: examen skill install --target {','.join(missing)}"
                if missing
                else None
            ),
        )
    return CheckResult(
        name="skill",
        ok=False,
        detail="no skill in ~/.claude, ~/.codex, or ~/.grok skills dirs",
        fix="Run: examen skill install",
    )


def check_code_review_graph() -> CheckResult:
    binary = shutil.which("code-review-graph")
    if binary is None:
        return CheckResult(
            name="code-review-graph",
            ok=False,
            detail="not on PATH",
            fix=(
                "Install code-review-graph "
                "(pip install code-review-graph or see "
                "https://github.com/tirth8205/code-review-graph)."
            ),
        )
    try:
        completed = subprocess.run(
            [binary, "--version"],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return CheckResult(
            name="code-review-graph",
            ok=False,
            detail=str(exc),
            fix="Reinstall code-review-graph and ensure it runs: code-review-graph --version",
        )
    version = (completed.stdout or completed.stderr or "").strip() or "unknown"
    if completed.returncode != 0:
        return CheckResult(
            name="code-review-graph",
            ok=False,
            detail=version,
            fix="code-review-graph --version failed; reinstall the package.",
        )
    return CheckResult(
        name="code-review-graph",
        ok=True,
        detail=version.splitlines()[0][:80],
    )


def check_graph_db(repo: Path | None = None) -> CheckResult:
    root = (repo if repo is not None else Path.cwd()).resolve()
    db = root / ".code-review-graph" / "graph.db"
    if db.is_file() and db.stat().st_size > 0:
        return CheckResult(
            name="graph.db",
            ok=True,
            detail=str(db),
        )
    placeholder = root / ".code-review-graph" / "codegraph.db"
    if placeholder.is_file():
        return CheckResult(
            name="graph.db",
            ok=False,
            detail=f"placeholder only at {placeholder}",
            fix="From this repo root run: code-review-graph build",
        )
    return CheckResult(
        name="graph.db",
        ok=False,
        detail=f"missing {db}",
        fix="From this repo root run: code-review-graph build",
    )


def run_doctor(repo: Path | None = None) -> list[CheckResult]:
    """Run all checks in display order."""
    return [
        check_python(),
        check_examen_version(),
        check_skill_install(),
        check_code_review_graph(),
        check_graph_db(repo),
    ]


def format_doctor_report(checks: list[CheckResult]) -> str:
    """Render a multi-line doctor report for the terminal."""
    lines: list[str] = ["Examen doctor", "-------------"]
    for check in checks:
        mark = "ok" if check.ok else "FAIL"
        lines.append(f"[{mark}] {check.name}: {check.detail}")
        if not check.ok and check.fix:
            lines.append(f"       → {check.fix}")
    failed = sum(1 for c in checks if not c.ok)
    if failed:
        lines.append("")
        lines.append(f"{failed} check(s) failed. Fix the items above, then re-run.")
    else:
        lines.append("")
        lines.append("All checks passed. Generate a quiz, then: examen serve")
    return "\n".join(lines) + "\n"


def doctor_exit_code(checks: list[CheckResult]) -> int:
    return 0 if all(c.ok for c in checks) else 1
