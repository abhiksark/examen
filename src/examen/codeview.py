# src/examen/codeview.py
"""Code-context presentation: file slicing and lightweight syntax emphasis.

Everything here turns an artifact file ref into the HTML the question
templates render. No HTTP, no database — pure functions over the filesystem,
safe to unit-test in isolation.
"""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from examen.artifact.types import FileRef


def parse_lines_spec(spec: str) -> list[tuple[int, int]]:
    """Parse a lines spec like '38', '38-48', '38,55-60'.

    Returns a list of (start, end) inclusive ranges (1-indexed).
    Returns [] if the spec is unparseable; callers treat empty as
    'show the whole file with a note'.
    """
    if not spec or not spec.strip():
        return []
    out: list[tuple[int, int]] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo_s, hi_s = part.split("-", 1)
            try:
                lo, hi = int(lo_s.strip()), int(hi_s.strip())
            except ValueError:
                return []
            out.append((lo, hi))
        else:
            try:
                n = int(part)
            except ValueError:
                return []
            out.append((n, n))
    return out


def load_code_context(repo_root: Path, file_ref: FileRef) -> str:
    """Load and slice file contents per the artifact's file ref.

    file_ref is {"path": str, "lines": str}. Failures degrade to a parenthesized
    note rather than raising; the runner should never 500 because the user moved
    the runner to a different machine than where the artifact was generated.
    """
    rel: str = file_ref["path"]
    spec: str = file_ref.get("lines", "")

    try:
        candidate = (repo_root / rel).resolve()
        repo_resolved = repo_root.resolve()
        candidate.relative_to(repo_resolved)
    except (ValueError, OSError):
        return "(invalid path)"

    if not candidate.is_file():
        return f"(file not available at {rel})"

    text = candidate.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    ranges = parse_lines_spec(spec)
    if not ranges:
        return text.rstrip("\n") + f"\n\n(unparseable line spec: {spec})"

    chunks: list[str] = []
    truncated = False
    for lo, hi in ranges:
        clipped_hi = min(hi, len(lines))
        if clipped_hi < hi:
            truncated = True
        if lo < 1 or lo > len(lines):
            continue
        chunks.append("\n".join(lines[lo - 1 : clipped_hi]))

    result = "\n".join(chunks) if chunks else ""
    if truncated:
        result += "\n(truncated)"
    return result


_PY_KEYWORDS = [
    "def", "class", "if", "elif", "else", "return", "raise", "try", "except",
    "finally", "for", "while", "import", "from", "as", "with", "yield",
    "lambda", "pass", "break", "continue", "in", "is", "not", "and", "or",
    "None", "True", "False", "async", "await", "global", "nonlocal",
]
_PY_KEYWORD_RE = re.compile(r"\b(" + "|".join(_PY_KEYWORDS) + r")\b")
_PY_STRING_RE = re.compile(r"('''.*?'''|\"\"\".*?\"\"\"|\".*?\"|'.*?')", re.DOTALL)
_PY_COMMENT_RE = re.compile(r"(#[^\n]*)")


def highlight_python(src: str) -> str:
    """Light regex-based Python syntax wrapping.

    Wraps keywords in <b>, comments in <i class="cm">, and string literals in
    <span class="str">. HTML-escapes the input first so any markup inside the
    source becomes safe entities before our wrappers go in.

    Not a real tokenizer: doesn't handle f-string expressions or nested quoting
    perfectly. Acceptable — this is visual emphasis, not parsing. Failure mode
    is wrong emphasis, never wrong rendering.
    """
    if not src:
        return ""
    # quote=False keeps ' and " as-is so the string regex can match them;
    # < and > are still escaped, which is the safety-critical part.
    escaped = html.escape(src, quote=False)
    # Order matters: strings first (so keywords inside strings don't get
    # wrapped), then comments, then keywords on what's left.
    escaped = _PY_STRING_RE.sub(r'<span class="str">\1</span>', escaped)
    escaped = _PY_COMMENT_RE.sub(r'<i class="cm">\1</i>', escaped)
    # Apply keyword wrapping only to segments OUTSIDE existing tags, so we
    # don't accidentally bold the word 'class' that lives inside the attribute
    # of a <span class="str"> wrapper we just inserted.
    parts = re.split(r"(<[^>]+>)", escaped)
    for i, part in enumerate(parts):
        if not part.startswith("<"):
            parts[i] = _PY_KEYWORD_RE.sub(r"<b>\1</b>", part)
    return "".join(parts)


def build_code_blocks(
    repo_root: Path, files: list[FileRef]
) -> list[dict[str, Any]]:
    """Turn artifact file refs into template-ready code blocks."""
    out: list[dict[str, Any]] = []
    for f in files:
        raw = load_code_context(repo_root, f)
        # Use the lowest start line if parseable, else fall back to 1.
        ranges = parse_lines_spec(f.get("lines", ""))
        start = ranges[0][0] if ranges else 1
        lines_label = f.get("lines", "")
        filename = f"{f['path']}:{lines_label}" if lines_label else f["path"]
        # If raw came back as a degradation note (starts with '(') just html-escape it.
        if raw.startswith("("):
            highlighted = html.escape(raw)
        else:
            highlighted = highlight_python(raw) if f["path"].endswith(".py") else html.escape(raw)
        out.append({
            "filename": filename,
            "lineno_start": start,
            "highlighted_html": highlighted,
        })
    return out
