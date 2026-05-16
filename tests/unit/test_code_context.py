# tests/unit/test_code_context.py
"""Tests for code context loading and line-spec parsing."""

from __future__ import annotations

from pathlib import Path

from examen.serve import _load_code_context, _parse_lines_spec


def test_parse_single_line() -> None:
    assert _parse_lines_spec("38") == [(38, 38)]


def test_parse_range() -> None:
    assert _parse_lines_spec("38-48") == [(38, 48)]


def test_parse_comma_mixed() -> None:
    assert _parse_lines_spec("38,55-60") == [(38, 38), (55, 60)]


def test_parse_whitespace_tolerant() -> None:
    assert _parse_lines_spec(" 38 - 48 ") == [(38, 48)]


def test_parse_invalid_returns_empty() -> None:
    # Caller treats empty as "unparseable, show whole file with a note"
    assert _parse_lines_spec("nonsense") == []
    assert _parse_lines_spec("") == []
    assert _parse_lines_spec("38-x") == []


def test_load_full_range(tmp_path: Path) -> None:
    f = tmp_path / "x.py"
    f.write_text("a\nb\nc\nd\ne\n")
    result = _load_code_context(tmp_path, {"path": "x.py", "lines": "2-4"})
    assert result == "b\nc\nd"


def test_load_single_line(tmp_path: Path) -> None:
    f = tmp_path / "x.py"
    f.write_text("a\nb\nc\n")
    result = _load_code_context(tmp_path, {"path": "x.py", "lines": "2"})
    assert result == "b"


def test_load_truncated_when_range_exceeds(tmp_path: Path) -> None:
    f = tmp_path / "x.py"
    f.write_text("a\nb\nc\n")
    result = _load_code_context(tmp_path, {"path": "x.py", "lines": "2-99"})
    assert "b\nc" in result
    assert "(truncated)" in result


def test_load_missing_file(tmp_path: Path) -> None:
    result = _load_code_context(tmp_path, {"path": "nope.py", "lines": "1-5"})
    assert "(file not available" in result
    assert "nope.py" in result


def test_load_path_escape_rejected(tmp_path: Path) -> None:
    result = _load_code_context(tmp_path, {"path": "../etc/passwd", "lines": "1"})
    assert "(invalid path)" in result


def test_load_unparseable_lines_returns_whole_file_with_note(tmp_path: Path) -> None:
    f = tmp_path / "x.py"
    f.write_text("a\nb\nc\n")
    result = _load_code_context(tmp_path, {"path": "x.py", "lines": "nonsense"})
    assert "a\nb\nc" in result
    assert "(unparseable line spec: nonsense)" in result
