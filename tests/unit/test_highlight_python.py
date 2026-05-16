# tests/unit/test_highlight_python.py
"""Tests for the regex-based Python syntax highlighter."""

from __future__ import annotations

from examen.serve import _highlight_python


def test_keyword_wrapped_in_b() -> None:
    out = _highlight_python("def foo():")
    assert "<b>def</b>" in out


def test_multiple_keywords() -> None:
    out = _highlight_python("if x: return None")
    assert "<b>if</b>" in out
    assert "<b>return</b>" in out


def test_comment_wrapped_in_i_muted() -> None:
    out = _highlight_python("x = 1  # the answer")
    assert '<i class="cm"># the answer</i>' in out


def test_string_double_quoted_wrapped() -> None:
    out = _highlight_python('msg = "hello"')
    assert '<span class="str">"hello"</span>' in out


def test_string_single_quoted_wrapped() -> None:
    out = _highlight_python("msg = 'hi'")
    assert '<span class="str">\'hi\'</span>' in out


def test_html_escaped_first() -> None:
    out = _highlight_python("x = '<script>'")
    # The < and > inside the string must be escaped BEFORE the string wrap
    assert "<script>" not in out  # no raw tag
    assert "&lt;script&gt;" in out


def test_keyword_inside_identifier_not_wrapped() -> None:
    # 'def_count' must not get 'def' highlighted
    out = _highlight_python("def_count = 1")
    assert "<b>def</b>_count" not in out


def test_empty_input() -> None:
    assert _highlight_python("") == ""
