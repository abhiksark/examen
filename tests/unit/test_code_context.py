# tests/unit/test_code_context.py
"""Tests for code context loading and line-spec parsing."""

from __future__ import annotations

from examen.serve import _parse_lines_spec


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
