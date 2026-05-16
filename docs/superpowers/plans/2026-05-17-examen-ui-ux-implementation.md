# Examen UI/UX Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild the runner UI per `docs/superpowers/specs/2026-05-17-examen-ui-ux-design.md` — light/dark themed, labeled confidence chips, real code context, fade-through stage transitions, bead-row progress, and a two-channel heatmap on the results screen.

**Architecture:** No new dependencies. Templates + CSS rewritten in place. Four small helpers added to `serve.py` (`_load_code_context`, `_highlight_python`, `_topic_verdict`, `_heatmap_grid`). Two tiny vanilla JS files (`theme-bootstrap.js`, `keyboard.js`). htmx stays exactly as is. No web fonts. No syntax highlighter library. No JS framework.

**Tech Stack:** Python 3.11, FastAPI, Jinja2, htmx (vendored), vanilla JS, pytest + FastAPI TestClient.

---

## File map

### Create
- `src/examen/templates/_chip.html` — single confidence chip
- `src/examen/templates/_bead_row.html` — progress beads partial
- `src/examen/templates/_code_block.html` — filename header + highlighted pre
- `src/examen/templates/_heatmap.html` — 3×5 grid component
- `src/examen/templates/_topic_card.html` — verdict card under heatmap
- `src/examen/templates/_theme_toggle.html` — ◐ toggle button
- `src/examen/static/theme-bootstrap.js` — sync `<head>` script (no FOUC)
- `src/examen/static/keyboard.js` — 1–5 selects chip, Enter advances
- `tests/unit/test_code_context.py` — `_parse_lines_spec`, `_load_code_context`
- `tests/unit/test_highlight_python.py` — `_highlight_python`
- `tests/unit/test_topic_verdict.py` — `_topic_verdict`
- `tests/unit/test_heatmap_grid.py` — `_heatmap_grid`
- `tests/smoke/test_ui_render.py` — full-page HTML contracts across all 4 screens

### Modify
- `src/examen/templates/base.html` — theme bootstrap + header + theme toggle slot
- `src/examen/templates/start.html` — single-column rewrite with pre-quiz line
- `src/examen/templates/question_stage1.html` — chip macro + bead row + stacked code
- `src/examen/templates/question_stage2.html` — locked chip + answer options + post-submit flash
- `src/examen/templates/results.html` — heatmap + stacked topic cards
- `src/examen/static/examen.css` — rewrite from 32 → ~300 lines (tokens + components)
- `src/examen/serve.py` — add helpers, extend template contexts, push `code_blocks` and `heatmap` data

### Delete
None.

---

## Conventions

- **TDD:** red → green → commit. Every behavioral change has a failing test first.
- **Commit messages:** conventional commits (`feat(area):`, `style:`, `test:`, `docs:`). No `Co-Authored-By` trailer when the author is already the same person. No Claude attribution.
- **Run from repo root:** `pytest`, `mypy src/examen`, `ruff check .` should all stay clean after each commit.
- **No type-ignores added** without a one-line `# reason:` comment.
- **Every Python file starts with `# src/path/to/file.py` comment** (project convention).

---

## Phase 0 — Branch and design tokens

### Task 0.1: Create feature branch

**Files:**
- Modify: git refs

- [ ] **Step 1: Confirm we're on a clean state**

Run: `git status`
Expected: working tree clean (or only `.superpowers/` untracked, which is gitignored).

- [ ] **Step 2: Create and switch to feature branch**

Run: `git checkout -b feat/v0.2-ui-redesign`
Expected: `Switched to a new branch 'feat/v0.2-ui-redesign'`.

- [ ] **Step 3: Confirm branch**

Run: `git branch --show-current`
Expected: `feat/v0.2-ui-redesign`.

No commit on this task.

---

### Task 0.2: Rewrite `examen.css` with design tokens (foundations only)

**Files:**
- Modify: `src/examen/static/examen.css` (full rewrite, tokens + base only — components come in later phases)

- [ ] **Step 1: Read the current CSS to confirm starting state**

Run: `wc -l src/examen/static/examen.css`
Expected: `32 src/examen/static/examen.css`.

- [ ] **Step 2: Replace with token-based foundation**

Write to `src/examen/static/examen.css`:

```css
/* src/examen/static/examen.css */

/* ------------------------------------------------------------------ */
/* Design tokens                                                       */
/* ------------------------------------------------------------------ */
:root {
  --bg: #f7f4ee;
  --fg: #1f1d1a;
  --muted: #6a6660;
  --border: #ece6d6;
  --surface-2: #fcfaf3;
  --accent: #1f1d1a;
  --good: #15803d;
  --warn: #b45309;

  --space-1: 0.25rem;
  --space-2: 0.5rem;
  --space-3: 0.75rem;
  --space-4: 1rem;
  --space-6: 1.5rem;
  --space-8: 2rem;
  --space-12: 3rem;

  --font-ui: ui-sans-serif, "Inter", system-ui, -apple-system, sans-serif;
  --font-mono: ui-monospace, "JetBrains Mono", "SF Mono", Menlo, monospace;
}

[data-theme="dark"] {
  --bg: #15171c;
  --fg: #e6e8ec;
  --muted: #7a8290;
  --border: #262a33;
  --surface-2: #1e2128;
  --accent: #5fd0c1;
  --good: #4ade80;
  --warn: #f4a85c;
}

/* ------------------------------------------------------------------ */
/* Base                                                                */
/* ------------------------------------------------------------------ */
*, *::before, *::after { box-sizing: border-box; }

html, body {
  margin: 0;
  padding: 0;
  background: var(--bg);
  color: var(--fg);
  font-family: var(--font-ui);
  font-size: 13px;
  line-height: 1.5;
}

body {
  min-height: 100vh;
}

.examen-root {
  max-width: 760px;
  margin: 0 auto;
  padding: var(--space-12) var(--space-4) var(--space-8);
}

h1 { font-size: 1.375rem; font-weight: 500; line-height: 1.2; margin: 0; }
h2 { font-size: 1.125rem; font-weight: 500; margin: var(--space-6) 0 var(--space-3); }
h3 { font-size: 0.9375rem; font-weight: 600; margin: 0 0 var(--space-2); }

p { margin: 0 0 var(--space-3); }

a { color: var(--fg); text-decoration: underline; text-decoration-color: var(--border); text-underline-offset: 3px; }
a:hover { text-decoration-color: var(--accent); }

button, input, select, textarea { font: inherit; color: inherit; }

button {
  background: var(--fg);
  color: var(--bg);
  border: 1px solid var(--fg);
  border-radius: 4px;
  padding: var(--space-2) var(--space-4);
  cursor: pointer;
  transition: opacity 180ms ease, background-color 180ms ease, border-color 180ms ease, transform 180ms ease;
}

button:hover:not(:disabled) { opacity: 0.85; }
button:disabled { opacity: 0.4; cursor: not-allowed; }

:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }

/* ------------------------------------------------------------------ */
/* Reduced motion                                                      */
/* ------------------------------------------------------------------ */
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    transition-duration: 0.01ms !important;
    animation-duration: 0.01ms !important;
  }
}

/* Components added in later phases. */
```

- [ ] **Step 3: Run the smoke suite to confirm nothing breaks**

Run: `pytest tests/smoke -x -q`
Expected: all pass (we haven't broken any HTML contracts yet).

- [ ] **Step 4: Commit**

```bash
git add src/examen/static/examen.css
git commit -m "style(css): rewrite to token-based design system with light/dark themes"
```

---

## Phase 1 — Theme infrastructure

### Task 1.1: `theme-bootstrap.js` — set `data-theme` before paint

**Files:**
- Create: `src/examen/static/theme-bootstrap.js`

- [ ] **Step 1: Create the bootstrap script**

Write to `src/examen/static/theme-bootstrap.js`:

```javascript
// src/examen/static/theme-bootstrap.js
// Runs synchronously in <head> before stylesheet parses. No FOUC.
(function () {
  var stored = null;
  try { stored = localStorage.getItem("examen-theme"); } catch (e) { /* private mode */ }
  var theme = stored;
  if (!theme || theme === "auto") {
    theme = (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches)
      ? "dark" : "light";
  }
  document.documentElement.setAttribute("data-theme", theme);
})();
```

- [ ] **Step 2: Verify file exists**

Run: `wc -l src/examen/static/theme-bootstrap.js`
Expected: ~13 lines.

- [ ] **Step 3: Commit**

```bash
git add src/examen/static/theme-bootstrap.js
git commit -m "feat(static): theme-bootstrap.js — sync <head> script, no FOUC"
```

---

### Task 1.2: `_theme_toggle.html` partial

**Files:**
- Create: `src/examen/templates/_theme_toggle.html`

- [ ] **Step 1: Create the partial**

Write to `src/examen/templates/_theme_toggle.html`:

```html
{# src/examen/templates/_theme_toggle.html #}
<button
  class="theme-toggle"
  type="button"
  aria-label="Cycle theme: auto, light, dark"
  title="Theme: auto"
  onclick="window.examenCycleTheme && window.examenCycleTheme(this)">◐</button>
```

- [ ] **Step 2: Commit**

```bash
git add src/examen/templates/_theme_toggle.html
git commit -m "feat(templates): theme toggle partial"
```

---

### Task 1.3: Theme toggle behavior inline in `theme-bootstrap.js`

**Files:**
- Modify: `src/examen/static/theme-bootstrap.js`

- [ ] **Step 1: Extend the bootstrap script with the cycle function**

Replace `src/examen/static/theme-bootstrap.js` with:

```javascript
// src/examen/static/theme-bootstrap.js
// Runs synchronously in <head> before stylesheet parses. No FOUC.
(function () {
  function resolve(stored) {
    if (stored === "light" || stored === "dark") return stored;
    return (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches)
      ? "dark" : "light";
  }

  var stored = null;
  try { stored = localStorage.getItem("examen-theme"); } catch (e) { /* private mode */ }
  document.documentElement.setAttribute("data-theme", resolve(stored));

  window.examenCycleTheme = function (btn) {
    var current = null;
    try { current = localStorage.getItem("examen-theme"); } catch (e) {}
    var next = current === "auto" || !current ? "light"
             : current === "light" ? "dark"
             : "auto";
    try { localStorage.setItem("examen-theme", next); } catch (e) {}
    var resolved = resolve(next === "auto" ? null : next);
    document.documentElement.setAttribute("data-theme", resolved);
    if (btn) btn.title = "Theme: " + next + (next === "auto" ? " (currently " + resolved + ")" : "");
  };
})();
```

- [ ] **Step 2: Commit**

```bash
git add src/examen/static/theme-bootstrap.js
git commit -m "feat(static): theme cycle function on window for the toggle button"
```

---

### Task 1.4: Wire theme into `base.html`

**Files:**
- Modify: `src/examen/templates/base.html`
- Test: `tests/smoke/test_ui_render.py` (new — first test added here)

- [ ] **Step 1: Create the smoke test file with the theme-bootstrap test**

Write to `tests/smoke/test_ui_render.py`:

```python
# tests/smoke/test_ui_render.py
"""Smoke tests for rendered HTML contracts across the redesigned UI."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    return TestClient(app)


def test_theme_bootstrap_in_head_before_stylesheet(client: TestClient) -> None:
    """The bootstrap script must load before the stylesheet to prevent FOUC."""
    r = client.get("/start")
    html = r.text
    head_chunk = html.split("</head>")[0]
    assert "theme-bootstrap.js" in head_chunk
    bootstrap_pos = head_chunk.find("theme-bootstrap.js")
    stylesheet_pos = head_chunk.find("examen.css")
    assert bootstrap_pos != -1 and stylesheet_pos != -1
    assert bootstrap_pos < stylesheet_pos


def test_theme_toggle_present_in_header(client: TestClient) -> None:
    r = client.get("/start")
    assert 'class="theme-toggle"' in r.text
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/smoke/test_ui_render.py -v`
Expected: both tests FAIL (theme-bootstrap.js and theme-toggle not yet wired).

- [ ] **Step 3: Rewrite `base.html`**

Replace `src/examen/templates/base.html` with:

```html
{# src/examen/templates/base.html #}
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{% block title %}Examen{% endblock %}</title>
  <script src="/static/theme-bootstrap.js"></script>
  <link rel="stylesheet" href="/static/examen.css">
  <script src="/static/htmx.min.js" defer></script>
</head>
<body>
  <header class="page-header">
    {% block header_left %}{% endblock %}
    <div class="page-header__spacer"></div>
    {% include "_theme_toggle.html" %}
  </header>
  <main class="examen-root">
    {% block content %}{% endblock %}
  </main>
</body>
</html>
```

- [ ] **Step 4: Add minimal `.page-header` CSS**

Append to `src/examen/static/examen.css`:

```css
/* ------------------------------------------------------------------ */
/* Page header                                                         */
/* ------------------------------------------------------------------ */
.page-header {
  display: flex;
  align-items: center;
  padding: var(--space-3) var(--space-4);
  max-width: 760px;
  margin: 0 auto;
  gap: var(--space-3);
}
.page-header__spacer { flex: 1; }

.theme-toggle {
  background: transparent;
  color: var(--muted);
  border: none;
  padding: var(--space-1) var(--space-2);
  font-size: 16px;
  cursor: pointer;
  border-radius: 4px;
  transition: color 180ms ease, background-color 180ms ease;
}
.theme-toggle:hover { color: var(--fg); background: var(--surface-2); }
```

- [ ] **Step 5: Run the smoke test to verify pass**

Run: `pytest tests/smoke/test_ui_render.py -v`
Expected: both tests PASS.

- [ ] **Step 6: Run the full smoke suite to confirm no regressions**

Run: `pytest tests/smoke -x -q`
Expected: all pass. (Existing tests assert content like "Start quiz" / "fixture-small-01" / etc., which the new base.html doesn't touch.)

- [ ] **Step 7: Commit**

```bash
git add src/examen/templates/base.html src/examen/templates/_theme_toggle.html src/examen/static/examen.css tests/smoke/test_ui_render.py
git commit -m "feat(ui): theme bootstrap + toggle wired into base layout"
```

---

## Phase 2 — Server helpers (TDD)

All four helpers go in `src/examen/serve.py`. Each is tested in its own unit test file.

### Task 2.1: `_parse_lines_spec` — parse `"38"`, `"38-48"`, `"38,55-60"`

**Files:**
- Create: `tests/unit/test_code_context.py`
- Modify: `src/examen/serve.py`

- [ ] **Step 1: Write the failing test**

Write to `tests/unit/test_code_context.py`:

```python
# tests/unit/test_code_context.py
"""Tests for code context loading and line-spec parsing."""

from __future__ import annotations

import pytest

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
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `pytest tests/unit/test_code_context.py -v`
Expected: ALL FAIL — `ImportError: cannot import name '_parse_lines_spec'`.

- [ ] **Step 3: Add the helper to `serve.py`**

Insert into `src/examen/serve.py` after the existing helper functions (before `_finalize`):

```python
def _parse_lines_spec(spec: str) -> list[tuple[int, int]]:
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
```

- [ ] **Step 4: Run the test to verify pass**

Run: `pytest tests/unit/test_code_context.py -v`
Expected: 5 PASS.

- [ ] **Step 5: Run mypy and ruff**

Run: `mypy src/examen/serve.py && ruff check src/examen/serve.py tests/unit/test_code_context.py`
Expected: clean.

- [ ] **Step 6: Commit**

```bash
git add src/examen/serve.py tests/unit/test_code_context.py
git commit -m "feat(serve): _parse_lines_spec for code context line ranges"
```

---

### Task 2.2: `_load_code_context` — read file slice with graceful degradation

**Files:**
- Modify: `tests/unit/test_code_context.py`
- Modify: `src/examen/serve.py`

- [ ] **Step 1: Add failing tests**

Append to `tests/unit/test_code_context.py`:

```python
from pathlib import Path

from examen.serve import _load_code_context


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
```

- [ ] **Step 2: Run to verify failures**

Run: `pytest tests/unit/test_code_context.py -v`
Expected: 6 new tests FAIL (`cannot import _load_code_context`).

- [ ] **Step 3: Add the helper to `serve.py`**

Insert after `_parse_lines_spec`:

```python
def _load_code_context(repo_root: Path, file_ref: dict) -> str:  # type: ignore[type-arg]
    """Load and slice file contents per the artifact's file ref.

    file_ref is {"path": str, "lines": str}. Failures degrade to a parenthesized
    note rather than raising; the runner should never 500 because the user moved
    the runner to a different machine than where the artifact was generated.
    """
    rel = file_ref["path"]
    spec = file_ref.get("lines", "")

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

    ranges = _parse_lines_spec(spec)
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
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/unit/test_code_context.py -v`
Expected: 11 PASS (5 parse + 6 load).

- [ ] **Step 5: Run mypy + ruff**

Run: `mypy src/examen/serve.py && ruff check .`
Expected: clean.

- [ ] **Step 6: Commit**

```bash
git add src/examen/serve.py tests/unit/test_code_context.py
git commit -m "feat(serve): _load_code_context with path-escape guard and graceful degradation"
```

---

### Task 2.3: `_highlight_python` — light regex-based syntax wrapping

**Files:**
- Create: `tests/unit/test_highlight_python.py`
- Modify: `src/examen/serve.py`

- [ ] **Step 1: Write the failing tests**

Write to `tests/unit/test_highlight_python.py`:

```python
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
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/unit/test_highlight_python.py -v`
Expected: 8 tests FAIL.

- [ ] **Step 3: Add the helper to `serve.py`**

Add at the top of `serve.py` next to other imports:

```python
import html
import re
```

(Skip if already imported. `html` and `re` are stdlib.)

Insert helper after `_load_code_context`:

```python
_PY_KEYWORDS = (
    "def class if elif else return raise try except finally "
    "for while import from as with yield lambda pass break continue "
    "in is not and or None True False async await global nonlocal"
).split()
_PY_KEYWORD_RE = re.compile(r"\b(" + "|".join(_PY_KEYWORDS) + r")\b")
_PY_STRING_RE = re.compile(r"('''.*?'''|\"\"\".*?\"\"\"|\".*?\"|'.*?')", re.DOTALL)
_PY_COMMENT_RE = re.compile(r"(#[^\n]*)")


def _highlight_python(src: str) -> str:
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
    escaped = html.escape(src)
    # Order matters: strings first (so keywords inside strings don't get
    # wrapped), then comments, then keywords on what's left.
    escaped = _PY_STRING_RE.sub(r'<span class="str">\1</span>', escaped)
    escaped = _PY_COMMENT_RE.sub(r'<i class="cm">\1</i>', escaped)
    escaped = _PY_KEYWORD_RE.sub(r"<b>\1</b>", escaped)
    return escaped
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/unit/test_highlight_python.py -v`
Expected: 8 PASS.

- [ ] **Step 5: Run mypy + ruff**

Run: `mypy src/examen/serve.py && ruff check .`
Expected: clean.

- [ ] **Step 6: Commit**

```bash
git add src/examen/serve.py tests/unit/test_highlight_python.py
git commit -m "feat(serve): _highlight_python regex-based light syntax wrapping"
```

---

### Task 2.4: `_topic_verdict` — verbatim one-liner per topic

**Files:**
- Create: `tests/unit/test_topic_verdict.py`
- Modify: `src/examen/serve.py`

- [ ] **Step 1: Write the failing test**

Write to `tests/unit/test_topic_verdict.py`:

```python
# tests/unit/test_topic_verdict.py
"""Tests for the topic verdict microcopy lookup."""

from __future__ import annotations

import pytest

from examen.serve import _topic_verdict


@pytest.mark.parametrize(
    "score, cal, expected_substr",
    [
        (0.85, 0.02, "knew you knew"),
        (0.85, -0.05, "knew you knew"),
        (0.65, -0.25, "more confident than warranted"),
        (0.40, -0.30, "confidently wrong"),
        (0.30, 0.10, "calibrated"),
        (0.70, 0.15, "hesitation"),
        (0.55, 0.00, "Mixed signal"),
    ],
)
def test_topic_verdict_branches(score: float, cal: float, expected_substr: str) -> None:
    out = _topic_verdict(score=score, calibration=cal, floor=2)
    assert expected_substr.lower() in out.lower()
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/unit/test_topic_verdict.py -v`
Expected: 7 FAIL — import error.

- [ ] **Step 3: Add the helper to `serve.py`**

Insert after `_highlight_python`:

```python
def _topic_verdict(*, score: float, calibration: float, floor: int) -> str:
    """One-line verdict for a topic on the results screen.

    First match wins. Drives the topic-card microcopy. The phrasing is
    deliberately verbatim and slightly opinionated — this is the moment the
    tool earns its name.
    """
    if score >= 0.8 and abs(calibration) <= 0.1:
        return "You knew it, and you knew you knew it. Solid."
    if score >= 0.6 and calibration <= -0.2:
        return "Got most right, but more confident than warranted."
    if score < 0.5 and calibration <= -0.2:
        return "You were confidently wrong here. Worth re-reading the recent diff."
    if score < 0.5 and calibration >= 0.0:
        return "Calibrated — you said you weren't sure, and you weren't."
    if score >= 0.6 and calibration >= 0.1:
        return "Got it right, mostly when you committed. Some hesitation."
    return "Mixed signal. Worth a second pass when you have time."
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/unit/test_topic_verdict.py -v`
Expected: 7 PASS.

- [ ] **Step 5: Commit**

```bash
git add src/examen/serve.py tests/unit/test_topic_verdict.py
git commit -m "feat(serve): _topic_verdict one-line microcopy per topic"
```

---

### Task 2.5: `_heatmap_grid` — 3×5 bin of topics

**Files:**
- Create: `tests/unit/test_heatmap_grid.py`
- Modify: `src/examen/serve.py`

- [ ] **Step 1: Write the failing tests**

Write to `tests/unit/test_heatmap_grid.py`:

```python
# tests/unit/test_heatmap_grid.py
"""Tests for the 3x5 heatmap bin function."""

from __future__ import annotations

from examen.serve import _heatmap_grid


def _topic(label: str, conf: float, score: float, cal: float) -> dict:  # type: ignore[type-arg]
    return {
        "id": label.replace("/", "_"),
        "label": label,
        "avg_confidence": conf,
        "score": score,
        "calibration": cal,
    }


def test_grid_shape() -> None:
    grid = _heatmap_grid([])
    # 3 confidence bands × 5 correctness bands
    assert list(grid.keys()) == ["very_sure", "somewhat", "unsure"]
    assert all(len(row) == 5 for row in grid.values())


def test_high_conf_correct_lands_top_right() -> None:
    t = _topic("auth", conf=4.5, score=0.95, cal=0.05)
    grid = _heatmap_grid([t])
    assert grid["very_sure"][4] == [t]
    assert grid["unsure"][0] == []


def test_high_conf_wrong_lands_top_left() -> None:
    t = _topic("billing", conf=4.5, score=0.10, cal=-0.40)
    grid = _heatmap_grid([t])
    assert grid["very_sure"][0] == [t]


def test_medium_conf_medium_score_lands_center() -> None:
    t = _topic("api", conf=3.0, score=0.50, cal=-0.05)
    grid = _heatmap_grid([t])
    assert grid["somewhat"][2] == [t]


def test_low_conf_low_score_lands_bottom_left() -> None:
    t = _topic("infra", conf=1.5, score=0.20, cal=0.05)
    grid = _heatmap_grid([t])
    assert grid["unsure"][1] == [t]  # score 0.2 → bucket 1 (0.2–0.4)


def test_score_edge_zero_lands_first_bucket() -> None:
    t = _topic("zero", conf=3.0, score=0.0, cal=0.0)
    grid = _heatmap_grid([t])
    assert grid["somewhat"][0] == [t]


def test_score_edge_one_lands_last_bucket() -> None:
    t = _topic("perfect", conf=5.0, score=1.0, cal=0.0)
    grid = _heatmap_grid([t])
    assert grid["very_sure"][4] == [t]


def test_multiple_topics_share_cell() -> None:
    a = _topic("a", conf=4.0, score=0.85, cal=0.0)
    b = _topic("b", conf=4.2, score=0.90, cal=0.0)
    grid = _heatmap_grid([a, b])
    assert len(grid["very_sure"][4]) == 2
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/unit/test_heatmap_grid.py -v`
Expected: 8 FAIL.

- [ ] **Step 3: Add the helper to `serve.py`**

Insert after `_topic_verdict`:

```python
def _conf_band(avg_conf: float) -> str:
    if avg_conf >= 3.5:
        return "very_sure"
    if avg_conf >= 2.5:
        return "somewhat"
    return "unsure"


def _score_bucket(score: float) -> int:
    """Bin score in [0,1] into 0..4."""
    # Treat 1.0 as the top bucket (not its own out-of-range bin).
    if score >= 1.0:
        return 4
    if score < 0.0:
        return 0
    return int(score * 5)


def _heatmap_grid(topics: list[dict]) -> dict[str, list[list[dict]]]:  # type: ignore[type-arg]
    """Bin topics into a 3x5 grid: (confidence_band, correctness_bucket).

    Topic dicts must carry `avg_confidence` (1–5 float) and `score` (0–1 float).
    Returns an ordered dict keyed by confidence band (very_sure, somewhat,
    unsure), each value a 5-element list of topic lists.
    """
    grid: dict[str, list[list[dict]]] = {  # type: ignore[type-arg]
        "very_sure": [[] for _ in range(5)],
        "somewhat": [[] for _ in range(5)],
        "unsure": [[] for _ in range(5)],
    }
    for t in topics:
        band = _conf_band(float(t["avg_confidence"]))
        bucket = _score_bucket(float(t["score"]))
        grid[band][bucket].append(t)
    return grid
```

- [ ] **Step 4: Run to verify pass**

Run: `pytest tests/unit/test_heatmap_grid.py -v`
Expected: 8 PASS.

- [ ] **Step 5: Run mypy + ruff + full unit suite**

Run: `mypy src/examen && ruff check . && pytest tests/unit -q`
Expected: clean and all unit tests pass.

- [ ] **Step 6: Commit**

```bash
git add src/examen/serve.py tests/unit/test_heatmap_grid.py
git commit -m "feat(serve): _heatmap_grid bins topics into 3x5 confidence × correctness"
```

---

## Phase 3 — Component partials + CSS

### Task 3.1: `.chip` component (partial + CSS)

**Files:**
- Create: `src/examen/templates/_chip.html`
- Modify: `src/examen/static/examen.css`

- [ ] **Step 1: Create the partial**

Write to `src/examen/templates/_chip.html`:

```html
{# src/examen/templates/_chip.html #}
{# Usage: {% include "_chip.html" with context %}
   Required context: chip_number (1..5), chip_label, chip_field_name,
   optional locked (bool, default False), checked (bool, default False) #}
{% set locked = locked|default(False) %}
{% set checked = checked|default(False) %}
<label class="chip{% if checked %} chip--on{% endif %}{% if locked %} chip--locked{% endif %}"
       data-value="{{ chip_number }}"
       {% if checked %}aria-pressed="true"{% else %}aria-pressed="false"{% endif %}>
  <input type="radio"
         name="{{ chip_field_name }}"
         value="{{ chip_number }}"
         {% if checked %}checked{% endif %}
         {% if locked %}disabled{% endif %}
         class="chip__input">
  <span class="chip__num">{{ chip_number }}</span>
  <span class="chip__word">{{ chip_label }}</span>
</label>
```

- [ ] **Step 2: Append `.chip` CSS to `examen.css`**

Append to `src/examen/static/examen.css`:

```css
/* ------------------------------------------------------------------ */
/* Chip (confidence)                                                   */
/* ------------------------------------------------------------------ */
.chip-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: var(--space-2);
  margin: var(--space-4) 0;
}

.chip {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 72px;
  padding: var(--space-2);
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 6px;
  cursor: pointer;
  text-align: center;
  transition: background-color 180ms ease, border-color 180ms ease, transform 180ms ease;
}

.chip:hover:not(.chip--locked) { border-color: var(--muted); }

.chip--on, .chip[aria-pressed="true"] {
  background: var(--fg);
  border-color: var(--fg);
}
.chip--on .chip__num, .chip--on .chip__word,
.chip[aria-pressed="true"] .chip__num,
.chip[aria-pressed="true"] .chip__word { color: var(--bg); }

.chip--locked { cursor: default; opacity: 0.95; }

.chip__input {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}

.chip__num {
  font-size: 18px;
  font-weight: 500;
  color: var(--fg);
  line-height: 1;
}
.chip__word {
  display: block;
  margin-top: var(--space-1);
  font-size: 11px;
  color: var(--muted);
  line-height: 1.25;
}

.chip:focus-within { outline: 2px solid var(--accent); outline-offset: 2px; }
```

- [ ] **Step 3: Commit**

```bash
git add src/examen/templates/_chip.html src/examen/static/examen.css
git commit -m "feat(ui): chip component — partial + CSS"
```

---

### Task 3.2: `.bead-row` component

**Files:**
- Create: `src/examen/templates/_bead_row.html`
- Modify: `src/examen/static/examen.css`

- [ ] **Step 1: Create the partial**

Write to `src/examen/templates/_bead_row.html`:

```html
{# src/examen/templates/_bead_row.html #}
{# Required context: beads = list of dicts {state: 'past'|'current'|'future', kind: 'baseline'|'drill'}
   plus qnum (int), qtotal (int) #}
<div class="bead-row" aria-label="Question {{ qnum }} of {{ qtotal }}">
  {% for b in beads %}
    <span class="bead bead--{{ b.state }} bead--{{ b.kind }}"></span>
  {% endfor %}
  <span class="bead-row__counter">Q {{ qnum }} / {{ qtotal }}</span>
</div>
```

- [ ] **Step 2: Append CSS**

Append to `src/examen/static/examen.css`:

```css
/* ------------------------------------------------------------------ */
/* Bead row + progress sliver                                          */
/* ------------------------------------------------------------------ */
.bead-row {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2) 0 var(--space-4);
  border-bottom: 1px solid var(--border);
  margin-bottom: var(--space-4);
}

.bead {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--border);
  transition: background-color 180ms ease, transform 180ms ease;
}
.bead--past, .bead--current { background: var(--fg); }
.bead--current { transform: scale(1.4); }

.bead--drill {
  width: 5px;
  height: 5px;
  border-radius: 0;
  transform: rotate(45deg);
}
.bead--drill.bead--current { transform: rotate(45deg) scale(1.4); }

.bead-row__counter {
  margin-left: auto;
  font-size: 11px;
  color: var(--muted);
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.progress-sliver {
  position: fixed;
  top: 0; left: 0; right: 0;
  height: 2px;
  background: var(--border);
  z-index: 10;
}
.progress-sliver__fill {
  height: 100%;
  background: var(--accent);
  transition: width 180ms ease;
}
```

- [ ] **Step 3: Commit**

```bash
git add src/examen/templates/_bead_row.html src/examen/static/examen.css
git commit -m "feat(ui): bead-row + progress-sliver components"
```

---

### Task 3.3: `.code-block` component

**Files:**
- Create: `src/examen/templates/_code_block.html`
- Modify: `src/examen/static/examen.css`

- [ ] **Step 1: Create the partial**

Write to `src/examen/templates/_code_block.html`:

```html
{# src/examen/templates/_code_block.html #}
{# Required context: block = {filename, lineno_start, highlighted_html} #}
<figure class="code-block">
  <figcaption class="code-block__filename">{{ block.filename }}</figcaption>
  <pre class="code-block__body"><code>{% for line in block.highlighted_html.splitlines() -%}
<span class="code-block__ln">{{ block.lineno_start + loop.index0 }}</span><span class="code-block__src">{{ line|safe }}</span>
{% endfor -%}</code></pre>
</figure>
```

- [ ] **Step 2: Append CSS**

Append to `src/examen/static/examen.css`:

```css
/* ------------------------------------------------------------------ */
/* Code block                                                          */
/* ------------------------------------------------------------------ */
.code-block {
  margin: var(--space-4) 0;
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 4px;
  overflow: hidden;
}

.code-block__filename {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--muted);
  padding: var(--space-2) var(--space-3);
  background: var(--bg);
  border-bottom: 1px solid var(--border);
  letter-spacing: 0.04em;
}

.code-block__body {
  margin: 0;
  padding: var(--space-3);
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.55;
  color: var(--fg);
  overflow-x: auto;
  white-space: pre;
}

.code-block__ln {
  display: inline-block;
  width: 2.5em;
  padding-right: var(--space-2);
  color: var(--muted);
  text-align: right;
  user-select: none;
}

.code-block__src .cm { color: var(--muted); }
.code-block__src .str { font-style: italic; }
.code-block__src b { font-weight: 600; }
```

- [ ] **Step 3: Commit**

```bash
git add src/examen/templates/_code_block.html src/examen/static/examen.css
git commit -m "feat(ui): code-block component"
```

---

### Task 3.4: `.heatmap` component

**Files:**
- Create: `src/examen/templates/_heatmap.html`
- Modify: `src/examen/static/examen.css`

- [ ] **Step 1: Create the partial**

Write to `src/examen/templates/_heatmap.html`:

```html
{# src/examen/templates/_heatmap.html #}
{# Required context: heatmap = {very_sure: [[topic,...],...], somewhat: [...], unsure: [...]}
   each row is a 5-element list of topic-lists.
   Each topic dict: {id, label, score, calibration, abbr} #}
<section class="heatmap" aria-label="Knowledge × calibration heatmap">
  <h2>Knowledge × calibration</h2>
  <div class="heatmap__grid">
    {% for band_label, band_key in [("very sure", "very_sure"), ("somewhat", "somewhat"), ("unsure", "unsure")] %}
      <div class="heatmap__ylabel">{{ band_label }}</div>
      {% for cell in heatmap[band_key] %}
        <div class="heatmap__cell{% if cell %} heatmap__cell--has{% endif %}{% for t in cell %}{% if band_key == 'very_sure' and loop.index0 < 999 %}{% endif %}{% endfor %}">
          {% for t in cell %}
            {%- set is_warn = (band_key == 'very_sure') and (t.score < 0.4) -%}
            <a class="heatmap__topic{% if is_warn %} heatmap__topic--warn{% endif %} heatmap__topic--tier-{{ 3 if t.score >= 0.66 else (2 if t.score >= 0.33 else 1) }}"
               href="#topic-{{ t.id }}"
               title="{{ t.label }} · score {{ '%.2f'|format(t.score) }} · cal {{ '%+.2f'|format(t.calibration) }}"
               data-warn="{{ 'true' if is_warn else 'false' }}">{{ t.abbr }}</a>
          {% endfor %}
          {% if not cell %}<span class="heatmap__empty">·</span>{% endif %}
        </div>
      {% endfor %}
    {% endfor %}
  </div>
  <div class="heatmap__xaxis">
    <span></span><span>wrong</span><span></span><span></span><span></span><span>right</span>
  </div>
  <p class="heatmap__legend">
    Top-right is good. Bottom-left is calibrated honesty.
    <span class="heatmap__warn-tag">Top-left is dangerous</span> — confident and wrong.
  </p>
</section>
```

- [ ] **Step 2: Append CSS**

Append to `src/examen/static/examen.css`:

```css
/* ------------------------------------------------------------------ */
/* Heatmap                                                             */
/* ------------------------------------------------------------------ */
.heatmap { margin: var(--space-8) 0; }

.heatmap__grid {
  display: grid;
  grid-template-columns: 90px repeat(5, 1fr);
  gap: 3px;
  background: var(--surface-2);
  padding: var(--space-3);
  border: 1px solid var(--border);
  border-radius: 4px;
}

.heatmap__ylabel {
  font-size: 11px;
  color: var(--muted);
  text-align: right;
  padding-right: var(--space-2);
  align-self: center;
}

.heatmap__cell {
  min-height: 44px;
  background: var(--bg);
  border-radius: 2px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 2px;
  padding: 2px;
}

.heatmap__empty { color: var(--muted); font-size: 11px; }

.heatmap__topic {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 36px;
  height: 28px;
  padding: 0 var(--space-2);
  border-radius: 2px;
  font-size: 11px;
  font-weight: 600;
  text-decoration: none;
  color: var(--fg);
  background: var(--border);
}

.heatmap__topic--tier-1 { background: var(--border); color: var(--fg); }
.heatmap__topic--tier-2 { background: var(--muted); color: var(--bg); }
.heatmap__topic--tier-3 { background: var(--fg); color: var(--bg); }
.heatmap__topic--warn { background: var(--warn); color: var(--bg); }

.heatmap__xaxis {
  display: grid;
  grid-template-columns: 90px repeat(5, 1fr);
  gap: 3px;
  margin-top: var(--space-2);
  font-size: 10px;
  color: var(--muted);
  text-align: center;
}

.heatmap__legend {
  margin-top: var(--space-3);
  font-size: 12px;
  color: var(--muted);
}
.heatmap__warn-tag { color: var(--warn); font-weight: 500; }
```

- [ ] **Step 3: Commit**

```bash
git add src/examen/templates/_heatmap.html src/examen/static/examen.css
git commit -m "feat(ui): heatmap component"
```

---

### Task 3.5: `.topic-card` component

**Files:**
- Create: `src/examen/templates/_topic_card.html`
- Modify: `src/examen/static/examen.css`

- [ ] **Step 1: Create the partial**

Write to `src/examen/templates/_topic_card.html`:

```html
{# src/examen/templates/_topic_card.html #}
{# Required context: t = {id, label, score, floor, verdict, warn (bool)} #}
<article id="topic-{{ t.id }}"
         class="topic-card{% if t.warn %} topic-card--warn{% endif %}">
  <div class="topic-card__title">{{ t.label }}</div>
  <div class="topic-card__score">
    {{ "%.2f"|format(t.score) }}
    <small>floor L{{ t.floor or 0 }}</small>
  </div>
  <p class="topic-card__verdict">{{ t.verdict }}</p>
</article>
```

- [ ] **Step 2: Append CSS**

Append to `src/examen/static/examen.css`:

```css
/* ------------------------------------------------------------------ */
/* Topic card                                                          */
/* ------------------------------------------------------------------ */
.topic-card {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: var(--space-2) var(--space-4);
  padding: var(--space-3) var(--space-4);
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 5px;
  margin-bottom: var(--space-2);
}

.topic-card--warn {
  border-left: 3px solid var(--warn);
  padding-left: calc(var(--space-4) - 2px);
}

.topic-card__title { font-weight: 600; font-size: 14px; color: var(--fg); }
.topic-card__score {
  font-family: var(--font-mono);
  font-size: 18px;
  color: var(--fg);
  line-height: 1;
  text-align: right;
}
.topic-card__score small {
  display: block;
  font-size: 10px;
  color: var(--muted);
  font-family: var(--font-ui);
  margin-top: var(--space-1);
  letter-spacing: 0.04em;
}
.topic-card__verdict {
  grid-column: 1 / -1;
  margin: 0;
  font-size: 12px;
  color: var(--muted);
  line-height: 1.4;
}
.topic-card--warn .topic-card__verdict { color: var(--warn); }
```

- [ ] **Step 3: Commit**

```bash
git add src/examen/templates/_topic_card.html src/examen/static/examen.css
git commit -m "feat(ui): topic-card component for results screen"
```

---

## Phase 4 — Screen rewrites

### Task 4.1: Start screen rewrite

**Files:**
- Modify: `src/examen/templates/start.html`
- Modify: `tests/smoke/test_ui_render.py`

- [ ] **Step 1: Add the failing test**

Append to `tests/smoke/test_ui_render.py`:

```python
def test_start_screen_has_eight_minutes_line(client: TestClient) -> None:
    r = client.get("/start")
    assert "minutes" in r.text
    assert "Confidence locked" in r.text


def test_start_screen_has_begin_button(client: TestClient) -> None:
    r = client.get("/start")
    # The verbatim button label is "Begin"
    assert "Begin" in r.text
    assert 'hx-post="/session/start"' in r.text


def test_start_screen_no_bead_row(client: TestClient) -> None:
    r = client.get("/start")
    assert 'class="bead-row"' not in r.text
```

- [ ] **Step 2: Run to see existing tests still pass + new ones fail**

Run: `pytest tests/smoke/test_ui_render.py -v`
Expected: previous 2 PASS, 3 new FAIL (button label, "Begin" not present yet — current template says "Start quiz").

- [ ] **Step 3: Rewrite `start.html`**

Replace `src/examen/templates/start.html`:

```html
{# src/examen/templates/start.html #}
{% extends "base.html" %}
{% block title %}Examen — {{ artifact.quiz_id }}{% endblock %}
{% block content %}
<section class="start">
  <h1>Examen</h1>
  <p class="start__lede">A self-examination for code you just shipped.</p>

  <p class="start__meta">
    {{ artifact.quiz_id }}
    &nbsp;·&nbsp; {{ artifact.repo.root }} @ {{ artifact.repo.commit[:7] }}
    {% if artifact.repo.branch %}({{ artifact.repo.branch }}{% if artifact.repo.dirty %}, dirty{% endif %}){% endif %}
    &nbsp;·&nbsp; {{ artifact.mode.kind }} mode
  </p>

  <h2>Topics</h2>
  <dl class="start__topics">
    {% for t in artifact.topics %}
      <dt>{{ t.label }}</dt>
      <dd>{{ (t.files|length) if t.files is defined else "" }}{% if t.files is defined %} file{{ "s" if (t.files|length) != 1 }}{% endif %}</dd>
    {% endfor %}
  </dl>

  <p class="start__counts">
    {{ artifact.questions | length }} questions · drills on miss · ~{{ ((artifact.questions|length) * 50 // 60) or 1 }} minutes
  </p>

  <form hx-post="/session/start" hx-target="body" hx-swap="outerHTML" class="start__form">
    <button type="submit">Begin</button>
  </form>

  <p class="start__note">Confidence locked before each answer.</p>
</section>
{% endblock %}
```

- [ ] **Step 4: Append `.start` CSS**

Append to `src/examen/static/examen.css`:

```css
/* ------------------------------------------------------------------ */
/* Start screen                                                        */
/* ------------------------------------------------------------------ */
.start__lede { font-size: 15px; color: var(--muted); margin: var(--space-2) 0 var(--space-6); }
.start__meta { font-family: var(--font-mono); font-size: 11px; color: var(--muted); margin-bottom: var(--space-6); }

.start__topics {
  display: grid;
  grid-template-columns: max-content 1fr;
  gap: var(--space-2) var(--space-4);
  margin: var(--space-3) 0 var(--space-6);
}
.start__topics dt { font-weight: 500; color: var(--fg); }
.start__topics dd { color: var(--muted); margin: 0; }

.start__counts { color: var(--muted); margin-bottom: var(--space-6); }
.start__form { margin-bottom: var(--space-4); }
.start__note { font-size: 11px; color: var(--muted); letter-spacing: 0.04em; }
```

- [ ] **Step 5: Run smoke suite**

Run: `pytest tests/smoke -x -q`
Expected: all pass. (The pre-existing `test_start_screen.py::test_start_screen_has_start_button` asserts the old `"Start quiz"` label — that test will FAIL now.)

If `test_start_screen_has_start_button` fails:

- [ ] **Step 6: Update the legacy test to match the new copy**

Edit `tests/smoke/test_start_screen.py`, change:
```python
assert "Start quiz" in r.text
```
to:
```python
assert "Begin" in r.text
```

- [ ] **Step 7: Re-run smoke suite**

Run: `pytest tests/smoke -x -q`
Expected: all pass.

- [ ] **Step 8: Commit**

```bash
git add src/examen/templates/start.html src/examen/static/examen.css tests/smoke/test_ui_render.py tests/smoke/test_start_screen.py
git commit -m "feat(ui): rewrite start screen with single-column layout + 'Begin' CTA"
```

---

### Task 4.2: Wire `code_blocks` and bead-row data through stage-1 handler

**Files:**
- Modify: `src/examen/serve.py`
- Modify: `src/examen/templates/question_stage1.html`
- Modify: `tests/smoke/test_ui_render.py`

- [ ] **Step 1: Add the failing tests**

Append to `tests/smoke/test_ui_render.py`:

```python
def _start_session(client: TestClient) -> str:
    r = client.post("/session/start", follow_redirects=False)
    # After /session/start the response is a 200 HTML page for the first question.
    # Extract session_id from the rendered URL inside the page form action.
    html = r.text
    # Form action is /session/{session_id}/question/{question_id}/confidence
    import re as _re
    m = _re.search(r"/session/([^/]+)/question/", html)
    assert m, "session_id not found in stage-1 HTML"
    return m.group(1)


def test_stage1_has_bead_row(client: TestClient) -> None:
    _start_session(client)
    # The first question is already rendered in the /session/start response.
    r = client.post("/session/start")
    assert 'class="bead-row"' in r.text


def test_stage1_has_five_chips(client: TestClient) -> None:
    r = client.post("/session/start")
    # 5 chips means 5 hidden radios with name="confidence" values 1..5
    for n in range(1, 6):
        assert f'name="confidence"' in r.text
        assert f'value="{n}"' in r.text


def test_stage1_has_code_block_with_actual_source(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # We need the artifact's repo.root to point somewhere with real files for this test.
    # The fixture references src/auth/session.py etc; we create those under a temp repo
    # and rebuild the app with a tweaked artifact.
    import json as _json
    artifact = _json.loads(FIXTURE.read_text())
    repo_dir = tmp_path / "repo"
    (repo_dir / "src" / "auth").mkdir(parents=True)
    (repo_dir / "src" / "auth" / "session.py").write_text(
        "\n".join([f"# line {i}" for i in range(1, 51)]) + "\n"
    )
    artifact["repo"]["root"] = str(repo_dir)
    artifact_path = tmp_path / "quiz.json"
    artifact_path.write_text(_json.dumps(artifact))

    app = build_app(artifact_path=artifact_path, history_db_path=tmp_path / "h.db")
    c = TestClient(app)
    r = c.post("/session/start")
    assert 'class="code-block"' in r.text
    # actual source lines from the temp repo
    assert "# line 12" in r.text


def test_stage1_code_block_degrades_when_file_missing(client: TestClient) -> None:
    # Default fixture's repo.root probably doesn't exist on the test machine.
    r = client.post("/session/start")
    # Either we have the file (skip) or we get the degradation note.
    if "(file not available" in r.text:
        assert "src/" in r.text  # the path is mentioned in the note
```

- [ ] **Step 2: Run to see failures**

Run: `pytest tests/smoke/test_ui_render.py -v`
Expected: at least 3 of the new 4 tests FAIL (bead-row, chips, code-block not yet wired).

- [ ] **Step 3: Update the stage-1 template**

Replace `src/examen/templates/question_stage1.html`:

```html
{# src/examen/templates/question_stage1.html #}
{% extends "base.html" %}
{% block title %}Q{{ qnum }} — {{ topic_label }}{% endblock %}
{% block content %}
<div class="progress-sliver">
  <div class="progress-sliver__fill" style="width: {{ (qnum * 100 / qtotal)|round(1) }}%"></div>
</div>

{% include "_bead_row.html" %}

<section class="question stage-1">
  <p class="question__prompt">{{ question.prompt }}</p>

  {% for block in code_blocks %}
    {% with block=block %}{% include "_code_block.html" %}{% endwith %}
  {% endfor %}

  <form hx-post="/session/{{ session_id }}/question/{{ question.id }}/confidence"
        hx-target="body" hx-swap="outerHTML transition:true"
        class="question__form">
    <fieldset class="chip-fieldset">
      <legend class="chip-fieldset__legend">How confident are you?</legend>
      <div class="chip-row" role="radiogroup">
        {% for n in range(1, 6) %}
          {% with chip_number=n,
                  chip_label=chip_labels[n-1],
                  chip_field_name="confidence",
                  checked=False,
                  locked=False %}
            {% include "_chip.html" %}
          {% endwith %}
        {% endfor %}
      </div>
    </fieldset>
    <button type="submit" id="continue-btn" disabled>Continue →</button>
  </form>
</section>

<script>
  (function () {
    var form = document.querySelector(".question__form");
    if (!form) return;
    var btn = form.querySelector("#continue-btn");
    form.addEventListener("change", function () {
      if (form.querySelector("input[name='confidence']:checked")) {
        btn.disabled = false;
      }
    });
  })();
</script>
{% endblock %}
```

- [ ] **Step 4: Add `.question__prompt` and related CSS**

Append to `src/examen/static/examen.css`:

```css
/* ------------------------------------------------------------------ */
/* Question                                                            */
/* ------------------------------------------------------------------ */
.question__prompt {
  font-size: 15px;
  line-height: 1.5;
  margin: 0 0 var(--space-4);
  color: var(--fg);
}

.chip-fieldset { border: none; padding: 0; margin: var(--space-6) 0 var(--space-3); }
.chip-fieldset__legend {
  font-size: 11px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--muted);
  margin-bottom: var(--space-2);
}

.locked-chip-row {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}
.locked-chip-row__msg { font-size: 12px; color: var(--muted); }
```

- [ ] **Step 5: Extend the stage-1 handler to pass code_blocks + chip_labels + qnum/qtotal/beads**

In `src/examen/serve.py`, locate the stage-1 handler (the GET `/session/.../question/...` route which renders `question_stage1.html`). Find the existing block that calls `templates.TemplateResponse(...)` with `name="question_stage1.html"` and replace its context dict.

First, add module-level constants near the top of `serve.py` (after imports):

```python
CHIP_LABELS = ["no idea", "guessing", "could be wrong", "pretty sure", "certain"]


def _build_code_blocks(repo_root: Path, files: list[dict]) -> list[dict]:  # type: ignore[type-arg]
    out: list[dict] = []  # type: ignore[type-arg]
    for f in files:
        raw = _load_code_context(repo_root, f)
        # Use the lowest start line if parseable, else fall back to 1.
        ranges = _parse_lines_spec(f.get("lines", ""))
        start = ranges[0][0] if ranges else 1
        lines_label = f.get("lines", "")
        filename = f"{f['path']}:{lines_label}" if lines_label else f["path"]
        # If raw came back as a degradation note (starts with '(') just html-escape it.
        if raw.startswith("("):
            highlighted = html.escape(raw)
        else:
            highlighted = _highlight_python(raw) if f["path"].endswith(".py") else html.escape(raw)
        out.append({
            "filename": filename,
            "lineno_start": start,
            "highlighted_html": highlighted,
        })
    return out


def _build_beads(state: SessionState, qnum: int) -> list[dict]:  # type: ignore[type-arg]
    total = max(qnum, state.questions_answered + state.budget_remaining)
    out: list[dict] = []  # type: ignore[type-arg]
    for i in range(1, total + 1):
        if i < qnum:
            st = "past"
        elif i == qnum:
            st = "current"
        else:
            st = "future"
        out.append({"state": st, "kind": "baseline"})
    return out
```

Then in the stage-1 handler, replace the context with:

```python
return templates.TemplateResponse(
    request=request,
    name="question_stage1.html",
    context={
        "session_id": session_id,
        "question": question,
        "topic_label": topic_label,
        "qnum": qnum,
        "qtotal": qtotal,
        "code_blocks": _build_code_blocks(
            Path(app.state.artifact["repo"]["root"]),
            question.get("context", {}).get("files", []),
        ),
        "chip_labels": CHIP_LABELS,
        "beads": _build_beads(state, qnum),
    },
)
```

(Adapt to the actual variable names already in the handler — `state`, `qnum`, `qtotal` are computed from the session.)

- [ ] **Step 6: Run smoke suite**

Run: `pytest tests/smoke -x -q`
Expected: new tests pass; existing stage-1 smoke tests in `test_confidence_lock.py` / `test_session_start.py` may need light adjustment if they asserted exact old HTML strings. Investigate any failure and fix the test to match the new contract (or fix a real regression in the handler).

- [ ] **Step 7: Run mypy + ruff**

Run: `mypy src/examen && ruff check .`
Expected: clean.

- [ ] **Step 8: Commit**

```bash
git add src/examen/templates/question_stage1.html src/examen/static/examen.css src/examen/serve.py tests/smoke/test_ui_render.py tests/smoke/test_confidence_lock.py tests/smoke/test_session_start.py
git commit -m "feat(ui): stage-1 with chips, bead-row, and real code context"
```

(Only include the tests/smoke files that were actually modified.)

---

### Task 4.3: Stage-2 with locked chip + answer options + post-submit flash

**Files:**
- Modify: `src/examen/templates/question_stage2.html`
- Modify: `src/examen/serve.py` (stage-2 handler context)
- Modify: `tests/smoke/test_ui_render.py`

- [ ] **Step 1: Add the failing test**

Append to `tests/smoke/test_ui_render.py`:

```python
def test_stage2_has_locked_chip(client: TestClient) -> None:
    # Walk: start, get session_id, post confidence=3
    r1 = client.post("/session/start")
    import re as _re
    m = _re.search(r"action=\"(/session/[^\"]+/confidence)\"", r1.text)
    assert m, "confidence form action not found"
    confidence_url = m.group(1)
    r2 = client.post(confidence_url, data={"confidence": "3"})
    assert r2.status_code == 200
    # Stage 2 must show exactly one chip with aria-pressed="true"
    assert r2.text.count('aria-pressed="true"') == 1
    # And it must be the value the user picked
    assert "could be wrong" in r2.text.lower()


def test_stage2_has_answer_options(client: TestClient) -> None:
    r1 = client.post("/session/start")
    import re as _re
    m = _re.search(r"action=\"(/session/[^\"]+/confidence)\"", r1.text)
    r2 = client.post(m.group(1), data={"confidence": "3"})
    # The fixture's q1 is type=mc, so radios with name="choice"
    assert 'name="choice"' in r2.text
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/smoke/test_ui_render.py -v -k stage2`
Expected: FAIL — old stage-2 template doesn't render a chip.

- [ ] **Step 3: Replace `question_stage2.html`**

```html
{# src/examen/templates/question_stage2.html #}
{% extends "base.html" %}
{% block title %}Q{{ qnum }} (answer) — {{ topic_label }}{% endblock %}
{% block content %}
<div class="progress-sliver">
  <div class="progress-sliver__fill" style="width: {{ (qnum * 100 / qtotal)|round(1) }}%"></div>
</div>

{% include "_bead_row.html" %}

<section class="question stage-2">
  <p class="question__prompt">{{ question.prompt }}</p>

  {% for block in code_blocks %}
    {% with block=block %}{% include "_code_block.html" %}{% endwith %}
  {% endfor %}

  <div class="locked-chip-row">
    <div class="chip-row" style="grid-template-columns: 120px;">
      {% with chip_number=locked_confidence,
              chip_label=chip_labels[locked_confidence-1],
              chip_field_name="confidence-display",
              checked=True,
              locked=True %}
        {% include "_chip.html" %}
      {% endwith %}
    </div>
    <span class="locked-chip-row__msg">locked at {{ locked_confidence }} · {{ chip_labels[locked_confidence-1] }}</span>
  </div>

  <form hx-post="/session/{{ session_id }}/question/{{ question.id }}/submit"
        hx-target="body" hx-swap="outerHTML transition:true"
        class="question__form">
    {% if question.type == "mc" %}
      <div class="answer-options" role="radiogroup">
        {% for opt in question.answer.options %}
          <label class="answer-option">
            <input type="radio" name="choice" value="{{ opt.id }}" required>
            <span>{{ opt.text }}</span>
          </label>
        {% endfor %}
      </div>
    {% elif question.type == "blast_radius" %}
      <div class="answer-options">
        {% for cand in question.answer.candidates %}
          <label class="answer-option">
            <input type="checkbox" name="choice" value="{{ cand }}">
            <span>{{ cand }}</span>
          </label>
        {% endfor %}
      </div>
    {% endif %}
    <button type="submit">Submit</button>
  </form>
</section>
{% endblock %}
```

- [ ] **Step 4: Append answer-option CSS**

Append to `src/examen/static/examen.css`:

```css
/* ------------------------------------------------------------------ */
/* Answer options                                                      */
/* ------------------------------------------------------------------ */
.answer-options {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  margin: var(--space-4) 0;
}

.answer-option {
  display: flex;
  align-items: flex-start;
  gap: var(--space-2);
  padding: var(--space-3);
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 4px;
  cursor: pointer;
  transition: border-color 180ms ease;
}
.answer-option:hover { border-color: var(--muted); }
.answer-option input { margin-top: 2px; }
.answer-option span { line-height: 1.4; }
```

- [ ] **Step 5: Extend stage-2 handler context**

In `serve.py`, find the stage-2 handler (renders `question_stage2.html` after confidence POST). Add to its context dict:

```python
"code_blocks": _build_code_blocks(
    Path(app.state.artifact["repo"]["root"]),
    question.get("context", {}).get("files", []),
),
"chip_labels": CHIP_LABELS,
"beads": _build_beads(state, qnum),
```

(plus the existing `locked_confidence`, `session_id`, `question`, `topic_label`, `qnum`, `qtotal`.)

- [ ] **Step 6: Run smoke suite**

Run: `pytest tests/smoke -x -q`
Expected: all pass.

- [ ] **Step 7: Commit**

```bash
git add src/examen/templates/question_stage2.html src/examen/static/examen.css src/examen/serve.py tests/smoke/test_ui_render.py
git commit -m "feat(ui): stage-2 with locked chip, answer options, code context"
```

---

### Task 4.4: Results screen rewrite (heatmap + topic cards)

**Files:**
- Modify: `src/examen/templates/results.html`
- Modify: `src/examen/serve.py` (results handler context)
- Modify: `tests/smoke/test_ui_render.py`

- [ ] **Step 1: Add the failing tests**

Append to `tests/smoke/test_ui_render.py`:

```python
def _complete_session(client: TestClient) -> str:
    """Walk through the whole fixture quiz, answering everything. Returns final URL."""
    import re as _re
    seen_session = None
    r = client.post("/session/start")
    while True:
        m = _re.search(r"/session/([^/]+)/question/([^/]+)/confidence", r.text)
        if not m:
            # Probably hit results
            break
        seen_session = m.group(1)
        qid = m.group(2)
        r = client.post(f"/session/{seen_session}/question/{qid}/confidence",
                        data={"confidence": "3"})
        # On stage 2, find submit URL and POST a choice
        sm = _re.search(r"/session/([^/]+)/question/([^/]+)/submit", r.text)
        if not sm:
            break
        # Pick first MC option or first blast_radius candidate
        choice_m = _re.search(r'name="choice"\s+value="([^"]+)"', r.text)
        if not choice_m:
            break
        r = client.post(f"/session/{sm.group(1)}/question/{sm.group(2)}/submit",
                        data={"choice": choice_m.group(1)}, follow_redirects=True)
    assert seen_session is not None
    return seen_session


def test_results_screen_has_heatmap(client: TestClient) -> None:
    sid = _complete_session(client)
    r = client.get(f"/session/{sid}/results")
    assert r.status_code == 200
    assert 'class="heatmap"' in r.text
    assert "Knowledge × calibration" in r.text


def test_results_screen_has_topic_cards(client: TestClient) -> None:
    sid = _complete_session(client)
    r = client.get(f"/session/{sid}/results")
    assert 'class="topic-card' in r.text
```

- [ ] **Step 2: Run to verify failure**

Run: `pytest tests/smoke/test_ui_render.py -v -k results`
Expected: FAIL.

- [ ] **Step 3: Extend results handler with heatmap + cards data**

In `serve.py`, find the results handler (renders `results.html`). It currently passes `topics: list[dict]` and `overall_score`, `overall_calib`, `qshown`. Extend the per-topic dicts with:

```python
# After the existing query that builds `topics`:
for t in topics:
    t["abbr"] = (t["label"].split("/")[-1][:4] if "/" in t["label"] else t["label"][:4]).strip()
    t["avg_confidence"] = float(t.get("avg_confidence", 3.0))
    t["verdict"] = _topic_verdict(
        score=float(t["score"]),
        calibration=float(t["calibration"]),
        floor=int(t.get("floor") or 0),
    )
    t["warn"] = t["avg_confidence"] >= 3.5 and float(t["score"]) < 0.4

heatmap = _heatmap_grid(topics)
topics_sorted = sorted(topics, key=lambda x: x["score"])  # worst first
```

(If `avg_confidence` is not currently computed, query it from the `answer` table: `AVG(confidence)` grouped by `topic_id` for the session.)

In the same handler, pass `heatmap=heatmap` and `topics=topics_sorted` to the template.

- [ ] **Step 4: Replace `results.html`**

```html
{# src/examen/templates/results.html #}
{% extends "base.html" %}
{% block title %}Results{% endblock %}
{% block content %}
<section class="results">
  <h1>Score {{ "%.2f"|format(overall_score) }} &nbsp;·&nbsp; Calibration {{ "%+.2f"|format(overall_calib) }}</h1>
  <p class="results__summary">
    {{ qshown }} questions
    {%- set warned = topics|selectattr("warn")|list %}
    {% if warned %} · <strong>{{ warned|length }} topic{{ "s" if (warned|length) != 1 }} flagged</strong>{% endif %}
  </p>

  {% include "_heatmap.html" %}

  <h2>Per topic</h2>
  {% for t in topics %}
    {% with t=t %}{% include "_topic_card.html" %}{% endwith %}
  {% endfor %}

  <p class="results__footer">
    <a href="/start">Back to start</a>
  </p>
</section>
{% endblock %}
```

- [ ] **Step 5: Append small results CSS**

Append to `src/examen/static/examen.css`:

```css
/* ------------------------------------------------------------------ */
/* Results screen                                                      */
/* ------------------------------------------------------------------ */
.results__summary { color: var(--muted); margin: var(--space-2) 0 var(--space-8); }
.results__footer { margin-top: var(--space-8); }
```

- [ ] **Step 6: Run smoke suite**

Run: `pytest tests/smoke -x -q`
Expected: all pass.

- [ ] **Step 7: Run full suite + mypy + ruff**

Run: `pytest && mypy src/examen && ruff check .`
Expected: all green.

- [ ] **Step 8: Commit**

```bash
git add src/examen/templates/results.html src/examen/static/examen.css src/examen/serve.py tests/smoke/test_ui_render.py
git commit -m "feat(ui): results screen with two-channel heatmap + stacked topic cards"
```

---

## Phase 5 — Polish (keyboard, post-submit flash, sanity sweep)

### Task 5.1: Keyboard shortcuts

**Files:**
- Create: `src/examen/static/keyboard.js`
- Modify: `src/examen/templates/base.html`

- [ ] **Step 1: Create the script**

Write to `src/examen/static/keyboard.js`:

```javascript
// src/examen/static/keyboard.js
// 1..5 selects the corresponding confidence chip; Enter advances the focused form.
(function () {
  function getActiveForm() {
    return document.querySelector("form.question__form");
  }

  document.addEventListener("keydown", function (e) {
    var form = getActiveForm();
    if (!form) return;

    // Don't hijack keys when the user is typing in an input or has a modifier
    var tag = (document.activeElement && document.activeElement.tagName) || "";
    if (tag === "INPUT" || tag === "TEXTAREA") return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;

    if (e.key >= "1" && e.key <= "5") {
      var input = form.querySelector('input[name="confidence"][value="' + e.key + '"]');
      if (input) {
        input.checked = true;
        input.dispatchEvent(new Event("change", { bubbles: true }));
        e.preventDefault();
      }
    } else if (e.key === "Enter") {
      var btn = form.querySelector("button[type=submit]");
      if (btn && !btn.disabled) {
        btn.click();
        e.preventDefault();
      }
    }
  });
})();
```

- [ ] **Step 2: Load it in `base.html`**

Edit `src/examen/templates/base.html`, add after the htmx script tag:

```html
<script src="/static/keyboard.js" defer></script>
```

- [ ] **Step 3: Commit**

```bash
git add src/examen/static/keyboard.js src/examen/templates/base.html
git commit -m "feat(ui): keyboard.js — 1-5 selects chip, Enter advances"
```

---

### Task 5.2: Post-submit border flash

**Files:**
- Modify: `src/examen/templates/question_stage2.html`
- Modify: `src/examen/static/examen.css`

- [ ] **Step 1: Add flash CSS**

Append to `src/examen/static/examen.css`:

```css
.answer-option.flash--good { border-color: var(--good); }
.answer-option.flash--warn { border-color: var(--warn); }
```

- [ ] **Step 2: Add an inline script to flash the chosen option on submit**

In `src/examen/templates/question_stage2.html`, append before `{% endblock %}`:

```html
<script>
  (function () {
    var form = document.querySelector("form.question__form");
    if (!form) return;
    form.addEventListener("htmx:beforeRequest", function () {
      var checked = form.querySelectorAll('input[name="choice"]:checked');
      if (!checked.length) return;
      checked.forEach(function (inp) {
        var lbl = inp.closest(".answer-option");
        if (lbl) lbl.classList.add("flash--good");
      });
    });
  })();
</script>
```

Note: this flashes `--good` on every submit. Distinguishing correct from wrong requires either a server-side hint in the response or a route the client polls. For v0.2 we use `--good` as a "you submitted" cue; the correctness signal lives on the results screen. If the user wants a real correct/wrong flash, that's a v0.3 follow-up.

- [ ] **Step 3: Run smoke suite**

Run: `pytest tests/smoke -x -q`
Expected: all pass.

- [ ] **Step 4: Commit**

```bash
git add src/examen/templates/question_stage2.html src/examen/static/examen.css
git commit -m "feat(ui): post-submit border flash on chosen answer option"
```

---

### Task 5.3: Fade-through on stage transitions

**Files:**
- Modify: `src/examen/static/examen.css`

- [ ] **Step 1: Append htmx view-transition CSS**

Append to `src/examen/static/examen.css`:

```css
/* ------------------------------------------------------------------ */
/* Stage transitions (htmx hx-swap="outerHTML transition:true")        */
/* ------------------------------------------------------------------ */
::view-transition-old(root) { animation: examen-fade-out 180ms ease forwards; }
::view-transition-new(root) { animation: examen-fade-in 180ms ease 180ms forwards; opacity: 0; }
@keyframes examen-fade-out { to { opacity: 0; } }
@keyframes examen-fade-in { to { opacity: 1; } }

@media (prefers-reduced-motion: reduce) {
  ::view-transition-old(root), ::view-transition-new(root) { animation: none; opacity: 1; }
}
```

Browsers that don't support `::view-transition-*` (older Firefox / Safari) get an instant swap, which is fine.

- [ ] **Step 2: Commit**

```bash
git add src/examen/static/examen.css
git commit -m "style(css): fade-through on stage transitions via view-transition pseudo-elements"
```

---

### Task 5.4: Final sweep — accessibility checklist + ruff + mypy

**Files:**
- No code changes expected; this is a verification task.

- [ ] **Step 1: Manually walk a quiz end-to-end**

Run: `examen serve tests/fixtures/example_quiz_small.json`
Open the URL. Click through the quiz. Verify:
- Theme toggle cycles auto → light → dark → auto and the page actually re-themes
- Chip click works, Enter advances when a chip is selected
- Pressing keys 1–5 selects chips
- Stage transitions fade (not a jarring cut), unless reduced-motion is on
- Code blocks render with real source (when the fixture's paths exist locally) or the degradation note (when they don't)
- Results screen heatmap renders, billing-style overconfident cell is amber, topic cards stack below
- Focus rings visible when tabbing

If any of these fail, file the bug as its own task and fix before committing.

- [ ] **Step 2: Run the full suite**

Run: `pytest && mypy src/examen && ruff check .`
Expected: all green.

- [ ] **Step 3: Update CHANGELOG**

Append to `CHANGELOG.md`:

```markdown
## [0.2.0] - 2026-05-17

### Changed
- Runner UI rewritten: light + dark themes, labeled confidence chips,
  stacked code-then-confidence layout, fade-through stage transitions,
  bead-row progress, two-channel heatmap on results.
- Code context is now actually loaded from the repo and rendered with
  light syntax highlighting (Python only).
- Keyboard shortcuts: 1-5 selects confidence chip, Enter advances.

### Added
- `_load_code_context`, `_highlight_python`, `_topic_verdict`,
  `_heatmap_grid` helpers in `serve.py`.
- `theme-bootstrap.js` (no-FOUC theme hydration), `keyboard.js`.
- Component partials: `_chip.html`, `_bead_row.html`, `_code_block.html`,
  `_heatmap.html`, `_topic_card.html`, `_theme_toggle.html`.

### Internal
- 26 new tests across `tests/unit/` (code context, syntax, verdict,
  heatmap binning) and `tests/smoke/` (per-screen HTML contracts).
```

- [ ] **Step 4: Commit**

```bash
git add CHANGELOG.md
git commit -m "docs: changelog for v0.2.0 UI/UX redesign"
```

- [ ] **Step 5: Tag**

```bash
git tag -a v0.2.0 -m "Examen v0.2.0 — UI/UX redesign"
git log --oneline -1
```

---

## Self-review checklist (run after completing all tasks)

- [ ] **Spec coverage**
  - Every "Decisions locked" row in spec §2 corresponds to a task: ✅ (theme tokens 0.2/1.x, chips 3.1/4.2, code 2.1/2.2/3.3/4.2, motion 5.3, progress 3.2/4.2, theme switch 1.x, heatmap 2.5/3.4/4.4)
  - All components in spec §4 have a partial + CSS task: ✅
  - All screens in spec §5 have a rewrite task: ✅
  - All four helpers in spec §6 have a TDD task: ✅
  - Test surface in spec §8 mapped to `tests/unit/` + `tests/smoke/`: ✅

- [ ] **Placeholder scan:** No "TBD", "TODO", "Add appropriate", "implement later". Every step has runnable content.

- [ ] **Type consistency:** Helper signatures consistent — `_load_code_context(repo_root, file_ref)`, `_highlight_python(src)`, `_topic_verdict(*, score, calibration, floor)`, `_heatmap_grid(topics)`. Template context keys consistent: `code_blocks`, `chip_labels`, `beads`, `heatmap`, `topics`.

- [ ] **DRY:** `_build_code_blocks` and `_build_beads` are shared between stage-1 and stage-2 handlers. Component partials are reused.

- [ ] **TDD:** Every behavioral helper has its failing test step before implementation.

- [ ] **Frequent commits:** ~22 commits across 5 phases.
