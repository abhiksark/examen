# tests/unit/test_doctor.py
"""Tests for examen doctor checks."""

from __future__ import annotations

from pathlib import Path

from examen.doctor import (
    check_graph_db,
    check_python,
    check_skill_install,
    doctor_exit_code,
    format_doctor_report,
)


def test_check_python_ok_on_supported() -> None:
    result = check_python()
    assert result.ok
    assert result.name == "python"


def test_skill_missing(tmp_path: Path) -> None:
    result = check_skill_install(tmp_path / "nope")
    assert not result.ok
    assert result.fix is not None
    assert "skill install" in result.fix


def test_skill_nested_detected(tmp_path: Path) -> None:
    nested = tmp_path / "examen"
    nested.mkdir()
    (nested / "SKILL.md").write_text("# skill\n", encoding="utf-8")
    result = check_skill_install(tmp_path)
    assert not result.ok
    assert "nested" in result.detail


def test_skill_ok(tmp_path: Path) -> None:
    (tmp_path / "SKILL.md").write_text("# skill\n", encoding="utf-8")
    result = check_skill_install(tmp_path)
    assert result.ok


def test_graph_db_missing(tmp_path: Path) -> None:
    result = check_graph_db(tmp_path)
    assert not result.ok
    assert "build" in (result.fix or "")


def test_graph_db_present(tmp_path: Path) -> None:
    db = tmp_path / ".code-review-graph" / "graph.db"
    db.parent.mkdir(parents=True)
    db.write_bytes(b"not-empty")
    result = check_graph_db(tmp_path)
    assert result.ok


def test_exit_code_and_report() -> None:
    from examen.doctor import CheckResult

    checks = [
        CheckResult("a", True, "ok"),
        CheckResult("b", False, "bad", fix="do x"),
    ]
    assert doctor_exit_code(checks) == 1
    text = format_doctor_report(checks)
    assert "[FAIL] b" in text
    assert "do x" in text
