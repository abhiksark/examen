# tests/unit/test_release_workflow.py
"""Guards for the trusted-publishing release workflow."""

from __future__ import annotations

import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PUBLISH_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "publish.yml"
MAKEFILE = REPO_ROOT / "Makefile"
DIST_SMOKE = REPO_ROOT / "scripts" / "smoke-dist.sh"


def test_publish_waits_for_full_validation_and_build() -> None:
    workflow = PUBLISH_WORKFLOW.read_text(encoding="utf-8")
    build_job = workflow.index("  build:")
    publish_job = workflow.index("  publish:")
    build_steps = workflow[build_job:publish_job]

    required_steps = (
        "ref: ${{ github.event.release.tag_name }}",
        "Verify release tag matches package version",
        "run: make check",
        "git diff --check",
        "git diff --exit-code",
        "run: make dist",
    )
    for step in required_steps:
        assert step in build_steps

    assert "needs: build" in workflow[publish_job:]


def test_distribution_and_manual_publish_are_fresh_and_scoped() -> None:
    makefile = MAKEFILE.read_text(encoding="utf-8")
    dist_target = makefile[makefile.index("dist: dist-clean"):makefile.index("# Remove")]
    publish_target = makefile[makefile.index("publish:"):makefile.index("# Deploy")]
    assert "./scripts/smoke-dist.sh" in dist_target
    assert "git status --porcelain --untracked-files=all" in publish_target
    assert "$(MAKE) dist" in publish_target

    pyproject = tomllib.loads(
        (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    )
    sdist_include = pyproject["tool"]["hatch"]["build"]["targets"]["sdist"]["include"]
    assert "/src" in sdist_include
    assert "/skill" in sdist_include
    assert all(not path.startswith("/docs") for path in sdist_include)

    landing = (REPO_ROOT / "src/examen/templates/landing.html").read_text(encoding="utf-8")
    assert f"v{pyproject['project']['version']}" in landing

    smoke = DIST_SMOKE.read_text(encoding="utf-8")
    assert "grep -q" not in smoke
    assert "skills/examen/examples/example_quiz.json" in smoke
    assert "connection = open_db(" in smoke
