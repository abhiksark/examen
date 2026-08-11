# tests/unit/test_cli_validate.py
"""Tests for `examen validate` and the skill-bundle source resolution."""

from __future__ import annotations

from pathlib import Path

from click.testing import CliRunner

from examen.cli import main
from examen.skill_install import skill_source

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def test_validate_accepts_good_artifact() -> None:
    result = CliRunner().invoke(main, ["validate", str(FIXTURE)])
    assert result.exit_code == 0
    assert "OK:" in result.output
    assert "topics" in result.output


def test_validate_rejects_malformed_json(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{ not valid json", encoding="utf-8")
    result = CliRunner().invoke(main, ["validate", str(bad)])
    assert result.exit_code == 1
    assert "INVALID" in result.output


def test_validate_rejects_schema_violation(tmp_path: Path) -> None:
    incomplete = tmp_path / "incomplete.json"
    incomplete.write_text('{"schema_version": 1}', encoding="utf-8")
    result = CliRunner().invoke(main, ["validate", str(incomplete)])
    assert result.exit_code == 1
    assert "INVALID" in result.output


def test_skill_source_resolves_to_a_real_bundle() -> None:
    # In this checkout the bundle resolves (packaged copy or repo-root source),
    # and whatever it resolves to must contain the skill entrypoint.
    src = skill_source()
    assert src is not None
    assert (src / "SKILL.md").is_file()
