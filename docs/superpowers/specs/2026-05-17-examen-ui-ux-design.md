# Examen UI/UX Redesign — Design Spec

**Date:** 2026-05-17
**Status:** v0.2 scope, supersedes the bare-minimum UI shipped in v0.1.0
**Scope:** Runner only — `src/examen/templates/`, `src/examen/static/`, light additions to `src/examen/serve.py`. Out of scope: artifact schema, adaptive loop, store, codegraph, CLI, Claude Code skill.

---

## 1. Goal

Make taking an Examen quiz feel deliberate, calm, and worth doing — not like a school exam. The current v0.1.0 UI works (97 tests pass, all flows function) but its 32-line stylesheet and placeholder code-context (literally the string `(code shown in browser; loaded from repo)`) actively undermine the product's premise. A self-examination tool that looks like a school exam form will be abandoned.

Two success criteria:

1. **The act of rating confidence forces real introspection** — not a quick number-picking reflex. The widget's labels carry this load.
2. **The results screen makes miscalibration legible at a glance** — without forcing the user to mentally translate calibration deltas. The two-channel heatmap is the centerpiece.

Hard constraint: no LLM calls, no outbound network, no web fonts. Pure system fonts, single CSS file, ~50 lines of vanilla JS, htmx for swaps.

## 2. Design decisions locked during brainstorming

| Decision | Choice | Rejected |
|---|---|---|
| Aesthetic | Light + dark themes, one design system | Single-theme; "honest paper" full-serif |
| Type | Sans throughout (`Inter` / system), mono for code | Serif prompts in both themes |
| Confidence widget | 5 labeled chips (`no idea / guessing / could be wrong / pretty sure / certain`) | Dots, segment bar, slider |
| Code context | Loaded server-side, stacked layout (prompt → code → confidence) | Side-by-side; collapsible fold-to-test |
| Motion | Fade-through (~180ms) on stage transitions | Hard cut; slide-and-fade |
| Progress | Bead row (10 dots) + 2px progress sliver | Number only; thin bar only |
| Theme switching | Auto from `prefers-color-scheme` with localStorage override toggle | Auto-only; manual-only |
| Results screen | Two-channel heatmap grid (Y = confidence band, X = correctness band) with topic-detail cards below as drill-down | Refined table; topic cards as primary |

## 3. Design system

### 3.1 Color tokens

Defined as CSS custom properties in `:root` (light) and overridden under `[data-theme="dark"]`.

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` | `#f7f4ee` | `#15171c` | Page surface |
| `--fg` | `#1f1d1a` | `#e6e8ec` | Body text |
| `--muted` | `#6a6660` | `#7a8290` | Labels, secondary text |
| `--border` | `#ece6d6` | `#262a33` | Rules, chip outlines |
| `--surface-2` | `#fcfaf3` | `#1e2128` | Code blocks, chip backgrounds |
| `--accent` | `#1f1d1a` | `#5fd0c1` | Active state, focus ring |
| `--good` | `#15803d` | `#4ade80` | Post-submit correct flash |
| `--warn` | `#b45309` | `#f4a85c` | Overconfidence flag, dangerous heatmap cell |

Dark theme gets one chromatic move (`--accent` teal) because pure-inverse on a dark surface is too cold. Light theme stays achromatic — the warmth comes from the cream surface, not from accent colors.

### 3.2 Typography

- **UI text:** `ui-sans-serif, "Inter", system-ui, sans-serif`
- **Code:** `ui-monospace, "JetBrains Mono", "SF Mono", monospace`
- **Sizes (rem):** `0.6875` (label · 11px), `0.8125` (UI · 13px), `0.9375` (prompt · 15px), `1.375` (display · 22px)
- **Line height:** 1.5 for body, 1.55 for code blocks, 1.2 for display
- **Letter spacing:** `0.06em` uppercase on labels; default elsewhere

No web fonts loaded. Every additional font is a network call, FOUT, and a privacy regression. The system stack is fine and we own it.

### 3.3 Motion

Single transition primitive applied to every interactive surface:

```css
transition: opacity 180ms ease, background-color 180ms ease, border-color 180ms ease, transform 180ms ease;
```

Used by: chip hover, chip selection, theme swap, stage 1 → stage 2 fade, post-submit border flash, fold open/close.

The stage transition is a 180ms fade-out / 180ms fade-in driven by an htmx `htmx:beforeSwap` hook that sets `opacity: 0` on the form, waits 180ms, swaps, then animates back to 1. No layout shift, no slide.

```css
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    transition-duration: 0.01ms !important;
    animation-duration: 0.01ms !important;
  }
}
```

### 3.4 Spacing

Scale: `0.25 0.5 0.75 1 1.5 2 3` rem. No values outside this scale.

Page max-width: `760px`, centered, 3rem top margin, 4rem bottom margin.

## 4. Components

### 4.1 `.chip` (confidence)

A row of 5 chips, laid out as `grid-template-columns: repeat(5, minmax(0, 1fr))` so they shrink on narrow viewports rather than overflow. Each chip is at least 72px tall, shows a number (18px) and a verbatim mental-state label (11px, `--muted`) under it.

| Number | Label |
|---|---|
| 1 | no idea |
| 2 | guessing |
| 3 | could be wrong |
| 4 | pretty sure |
| 5 | certain |

States:
- `default` — `--surface-2` background, `--border` outline
- `:hover` — outline darkens one step (no fill change)
- `:focus-visible` — 2px `--accent` outline at 2px offset
- `aria-pressed="true"` — `--fg` background, `--bg` text, both number and label

Markup pattern: each chip is a `<label>` wrapping a hidden `<input type="radio" name="confidence" value="N">`. Click the chip, the input gets `:checked`, the label updates via CSS. Keyboard: `1`–`5` keys also select.

ARIA: the fieldset has `aria-labelledby` pointing to the "How confident are you?" legend. Each chip is treated as a radio.

### 4.2 `.code-block`

A `<figure>` with a `<figcaption class="code-block__filename">` showing `auth/middleware.py:38–48` (mono, 11px, `--muted`, `--surface-2` background) and a `<pre><code>` body.

Light syntax highlighting via a server-side regex pass (Python only):
- Keywords (`def class if elif else return raise try except finally for while import from as with`) → wrapped in `<b>` (font-weight 600, no color change)
- Comments (`#…`) → wrapped in `<i>` with `color: var(--muted)`
- String literals (single, double, triple-quoted) → wrapped in `<span class="str">` with no color change (italic only)

Non-Python files render as plain mono.

Line numbers: rendered as a non-selectable left gutter (`user-select: none`), `--muted`, with 0.5rem right padding. Wrap behavior: horizontal scroll, no wrapping (keeps code aligned).

### 4.3 `.bead-row`

A row of dots (6px circles, 8px gaps), inline-flex. Length is dynamic: it starts at the baseline question count from the artifact and grows as the user enters drills (server pushes the updated count via the partial). The `aria-label` updates accordingly (`"Question 3 of 12"` once two drills have been inserted).

| State | Style |
|---|---|
| Before current | `background: var(--fg)` |
| Current | `background: var(--fg); transform: scale(1.4)` |
| Future | `background: var(--border)` |
| Drill (inserted between baselines) | Diamond shape (3px rotated square), same color rules |

Container has `aria-label="Question 3 of 10"` updated server-side per question. Drill beads are rendered as the user enters drills (server pushes the updated count).

### 4.4 `.progress-sliver`

A `2px` bar fixed at the very top edge of the viewport, full width, `background: var(--border)` with an inner `background: var(--accent)` element sized to `width: calc(qnum / qtotal * 100%)`. Present on question screens, absent on `/start` and `/results`.

### 4.5 `.heatmap`

A CSS grid: 3 rows (confidence bands: 4–5, 3, 1–2) × 5 columns (correctness bands by score: 0–0.2, 0.2–0.4, 0.4–0.6, 0.6–0.8, 0.8–1.0). Y-axis labels (`very sure / somewhat / unsure`) to the left of each row; X-axis labels (`wrong ← → right`) below.

Topics are placed into cells. Each occupied cell is a `.topic-cell` containing a short label abbreviation (4–5 chars, derived from topic label or topic ID). Color tier from score:
- Score ≥ 0.66 → `tier-3` (`--fg` background, `--bg` text)
- Score 0.33–0.66 → `tier-2` (`--muted` background, `--bg` text)
- Score < 0.33 → `tier-1` (`--border` background, `--fg` text)

Override: any topic in the high-confidence row (`4–5`) AND in one of the two leftmost correctness columns (score < 0.4) — i.e., the high-confidence-and-wrong corner — gets `--warn` background, `--bg` text, regardless of tier. This is the literal "confidently wrong" cell the tool exists to surface.

Cell hover shows a small tooltip (`<title>`-based, accessible by default): `auth/middleware · score 0.85 · calibration +0.02`. Click scrolls to the topic-detail card below.

Empty cells render as `.` in `--muted`. Below the grid, one-line legend: `Top-right is good. Bottom-left is calibrated honesty. Top-left is dangerous — confident and wrong.`

### 4.6 `.topic-card`

Stacked below the heatmap, one card per topic in score order (worst first). Each card shows:
- Topic label (14px, semibold)
- Score (mono, 18px) with `floor L{n}` underneath
- One-line verdict from `_topic_verdict()` — a verbatim sentence picked from ~6 templates based on score and miscalibration deltas

Overconfident topics get `border-left: 3px solid var(--warn)` and a subtle `--warn` tint on the background.

### 4.7 `.theme-toggle`

A single `◐` button (16px, `--muted` foreground, no background, no border) in the page header, top-right. Click cycles `auto → light → dark → auto`. Current state in the `title` attribute (`Theme: auto (currently light) — click to override`). State persists to `localStorage["examen-theme"]` (values: `"auto" | "light" | "dark"`).

## 5. Screens

### 5.1 Start screen (`/start`)

Single column, no progress bar, no bead row.

```
                                                              ◐
Examen
A self-examination for code you just shipped.

quiz-abc123 · examen-test @ a1b2c3d (main) · diff mode

Topics
  auth/middleware       3 files
  billing/charges       5 files
  api/serializers       2 files
  infra/queues          4 files

10 questions · drills on miss · ~8 minutes

                                              [ Begin ]

Confidence locked before each answer.
```

### 5.2 Question stage 1 (`/session/.../question/...`)

```
██░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░  ◐
●●○○○○○○○○                                        Q 3 / 10

If verify_token raises ExpiredSignatureError, which call path
is invoked next?

  ┌─ auth/middleware.py:38–48 ────────────────────────────┐
  │ 38  def verify_request(req):                          │
  │ 39    token = req.headers.get("Authorization")        │
  │ 40    if not token:                                   │
  │ 41      raise Unauthorized()                          │
  │ 42    try:                                            │
  │ 43      decoded = verify_token(token)                 │
  │ 44    except ExpiredSignatureError:                   │
  │ 45      # ← what happens here?                        │
  │ 46      return refresh_session(req)                   │
  └───────────────────────────────────────────────────────┘

  How confident are you?

  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐
  │  1   │ │  2   │ │  3   │ │  4   │ │  5   │
  │ no   │ │ guess│ │ could│ │pretty│ │cert- │
  │ idea │ │ -ing │ │ be   │ │ sure │ │ ain  │
  │      │ │      │ │wrong │ │      │ │      │
  └──────┘ └──────┘ └──────┘ └──────┘ └──────┘

                                       [ Continue → ]
```

`Continue →` is disabled until a chip is selected. No "back" button (confidence is locked once submitted — this is the whole point).

### 5.3 Question stage 2 (same URL, post-confidence)

Same code block. Confidence chip row replaced with a static, non-interactive locked-state display: a single chip rendered at `aria-pressed="true"` with the locked value, plus the line `locked at 3 · could be wrong` next to it. Answer options (radio for `mc`, checkbox group for `blast_radius`) below. `Submit` button below answer options.

The fade-through happens between 5.2 and 5.3.

After submit, the chosen answer briefly highlights with a 2px `--good` (or `--warn`) border for 600ms before the next question loads. This is the only place we use a green/red signal.

### 5.4 Results screen (`/session/.../results`)

```
                                                              ◐
Score 0.61  ·  Calibration −0.18
10 questions · 1 topic flagged

Knowledge × calibration

         wrong               right
        ┌────┬────┬────┬────┬────┐
very    │bill│ ·  │ ·  │ ·  │auth│  ← billing in the
sure    │ ⚠  │    │    │    │    │     dangerous cell
        ├────┼────┼────┼────┼────┤
somewhat│ ·  │ ·  │ api│ ·  │ ·  │
        ├────┼────┼────┼────┼────┤
unsure  │ ·  │infr│ ·  │ ·  │ ·  │
        └────┴────┴────┴────┴────┘
            how often correct →

Top-right is good. Bottom-left is calibrated honesty.
Top-left is dangerous — confident and wrong.

──────────────────────────────────────────────────────────

billing/charges                              0.42  floor L2
You were confidently wrong twice. Worth re-reading the
recent diff.

infra/queues                                 0.55  floor L2
Calibrated — you said you weren't sure, and you weren't.

api/serializers                              0.70  floor L3
Right on the questions you committed to. Some uncertainty
around edges.

auth/middleware                              0.85  floor L4
You knew it, and you knew you knew it. Solid.

[ Back to start ]   [ History → ]
```

## 6. Server-side helpers (additions to `serve.py`)

### 6.1 `_load_code_context(repo_root: Path, file_ref: dict) -> str`

Reads `repo_root / file_ref["path"]` and slices to `file_ref["lines"]` (1-indexed inclusive). The schema declares `lines` as a free-form string, but in practice the generator emits one of: `"38-48"` (range), `"38"` (single line), or `"38,55-60"` (comma-separated mix). The helper parses all three forms; anything else falls back to the whole file with a `(unparseable line spec: {lines})` note. Returns the raw source string.

Failure modes (all degrade, never raise to the response):
- File missing → returns `(file not available at {path})`
- Lines out of range → returns whatever exists with a `(truncated)` note
- Path escapes `repo_root` (e.g. `../../etc/passwd`) → returns `(invalid path)` (this is a defense-in-depth check; the artifact is trusted but artifacts can be hand-edited)

### 6.2 `_highlight_python(src: str) -> str`

Returns HTML-safe string with `<b>`, `<i>`, and `<span class="str">` wrappers around Python keywords / comments / string literals. Implemented as a single ordered regex pass with HTML-escape applied first. Non-Python sources should be passed through `html.escape()` only.

Not a real tokenizer. Doesn't handle nested strings perfectly. Acceptable: this is light visual emphasis, not a parser. Test cases lock the behavior.

### 6.3 `_topic_verdict(score: float, calibration: float, floor: int) -> str`

Returns one of ~6 verbatim sentences from a lookup table:

| Condition | Verdict |
|---|---|
| score ≥ 0.8 AND \|calibration\| ≤ 0.1 | "You knew it, and you knew you knew it. Solid." |
| score ≥ 0.6 AND calibration ≤ −0.2 | "Got most right, but more confident than warranted." |
| score < 0.5 AND calibration ≤ −0.2 | "You were confidently wrong here. Worth re-reading the recent diff." |
| score < 0.5 AND calibration ≥ 0.0 | "Calibrated — you said you weren't sure, and you weren't." |
| score ≥ 0.6 AND calibration ≥ 0.1 | "Got it right, mostly when you committed. Some hesitation." |
| (default) | "Mixed signal. Worth a second pass when you have time." |

Order matters; first match wins. Drives the topic-card microcopy.

### 6.4 `_heatmap_grid(topic_summaries: list[dict]) -> dict`

Bins topics into (confidence_band, correctness_band) cells. Confidence bands: 1–2 → "unsure", 3 → "somewhat", 4–5 → "very_sure". Correctness bands: by score, 5 equal buckets from 0–1. Returns a 3×5 grid where each cell is a list of topics in it.

Average per-topic confidence is computed from the session's answers, not from any per-question lookup. (This data is already in the store; the helper just queries it.)

### 6.5 Stage-1 and stage-2 handlers

Both extend their template context with `code_blocks`: `list[{"filename": str, "lineno_start": int, "highlighted_html": str}]`. The template renders one `_code_block.html` partial per file in the question's `context.files`.

The repo root for `_load_code_context` comes from `artifact.repo.root` (already in the artifact). If the user runs the runner from a different machine than the one Claude Code ran on, paths may not resolve — the degradation note handles this gracefully.

### 6.6 Results handler

Computes `heatmap_grid` and `topic_verdicts` and passes both to `results.html`. Existing scoring logic in `adaptive/scoring.py` is unchanged.

## 7. Files: create / modify / delete

### Create
- `src/examen/templates/_chip.html`
- `src/examen/templates/_bead_row.html`
- `src/examen/templates/_code_block.html`
- `src/examen/templates/_heatmap.html`
- `src/examen/templates/_topic_card.html`
- `src/examen/templates/_theme_toggle.html`
- `src/examen/static/theme-bootstrap.js` (~20 lines, sync-loaded in `<head>`)
- `src/examen/static/keyboard.js` (~50 lines, 1-5 chip select + Enter advance)
- `tests/test_serve_ui.py`
- `tests/test_code_context.py`
- `tests/test_topic_verdict.py`

### Modify
- `src/examen/templates/base.html` (theme bootstrap, header, theme toggle slot)
- `src/examen/templates/start.html` (single column, "~8 minutes" line)
- `src/examen/templates/question_stage1.html` (chip macro, bead row, stacked layout)
- `src/examen/templates/question_stage2.html` (locked chip, answer options, post-submit flash hook)
- `src/examen/templates/results.html` (heatmap + topic cards)
- `src/examen/static/examen.css` (rewrite: 32 → ~300 lines)
- `src/examen/serve.py` (add 4 helpers above, extend template contexts)

### Delete
None.

## 8. Testing strategy

Three new test files. All run against the existing FastAPI TestClient pattern.

### `tests/test_serve_ui.py`

Asserts the rendered HTML contracts that matter for UX correctness — never CSS specifics (CSS testing in unit tests is brittle and changes break tests without breaking the product).

- `test_theme_bootstrap_present` — every page has the inline `<script>` in `<head>` that sets `data-theme` before paint.
- `test_bead_row_on_question_only` — bead row partial appears in stage-1/stage-2 HTML, absent from start/results.
- `test_chip_semantics` — stage-1 has 5 chips, each wrapping a hidden radio with `name="confidence"` and values 1–5.
- `test_locked_chip_in_stage2` — stage-2 has exactly one chip with `aria-pressed="true"` and the locked value.
- `test_code_block_renders_actual_source` — given a temp file with known content and an artifact pointing at it, the rendered HTML contains the actual lines (not the v0.1.0 placeholder).
- `test_code_block_degrades_when_file_missing` — when the path is bogus, the page still renders and contains the degradation note.
- `test_heatmap_warn_cell` — given a session with an overconfident topic, the rendered heatmap contains a cell with `data-warn="true"`.
- `test_topic_card_order` — topic cards are ordered worst-score-first.

### `tests/test_code_context.py`

Unit tests for `_load_code_context` and `_highlight_python`.

- `test_load_full_range` / `test_load_truncated` / `test_load_missing` / `test_load_path_escape`
- `test_highlight_keyword_wrapped_in_b`
- `test_highlight_comment_wrapped_in_i_muted`
- `test_highlight_string_wrapped`
- `test_highlight_html_escapes_first` (input `<script>` becomes `&lt;script&gt;` before highlighting runs)
- `test_highlight_non_python_passthrough` (a `.js` file just gets HTML-escaped, no wrappers)

### `tests/test_topic_verdict.py`

Table test covering each branch of `_topic_verdict`, plus the default fallback. ~7 cases.

### What we deliberately don't test

- Exact pixel/CSS values
- Theme toggle JS behavior (manual, captured in the design but not in the suite — would require headless browser, out of scope)
- Keyboard JS behavior (same reason)
- Animation timing

## 9. Non-goals (what this redesign does NOT do)

- Doesn't add a new question type (`predict_output` stays deferred to v0.2.0+)
- Doesn't change the adaptive loop or scoring math
- Doesn't change the artifact schema
- Doesn't add an "edit your answer" / back button
- Doesn't add a multi-user mode, account system, or sync
- Doesn't add real-time updates or WebSockets
- Doesn't add a syntax highlighter library
- Doesn't add web fonts
- Doesn't add an animation library
- Doesn't add a JS framework

## 10. Accessibility checklist

- Color contrast: every `--fg`/`--bg` pair clears WCAG AA 4.5:1 in both themes (verified at spec time).
- Focus rings: every interactive element has a visible 2px `--accent` focus ring at 2px offset. Default browser ring is overridden, not removed.
- `prefers-reduced-motion`: zeros all transition durations.
- `prefers-color-scheme`: respected by default; toggle is an override, not a replacement.
- Keyboard: tab order is linear (theme toggle → chips → continue → submit), `1`–`5` shortcut chips, Enter advances.
- ARIA: chip group is a proper radio fieldset; bead row has `aria-label`; heatmap cells have hover tooltips (also accessible via `<title>`).
- No interactive feedback relies on color alone (the post-submit flash is paired with the existing answer-correctness indicator in the next question's preamble).

## 11. Risks and mitigations

| Risk | Mitigation |
|---|---|
| The verbatim chip labels feel cute and lose meaning over time | Labels stay literal and direct; if they grate, swap them in a single point — `templates/_chip.html` |
| Theme toggle FOUC (flash of wrong theme on initial paint) | `theme-bootstrap.js` is loaded synchronously in `<head>` before the stylesheet parses |
| `_highlight_python` regex breaks on weird code (f-strings with embedded code, docstrings spanning multi-line strings with quotes inside) | Test cases lock current behavior; failure mode is visual-only (wrong emphasis), never affects question correctness. If this becomes a real problem, add Pygments behind a feature flag — but only after measuring |
| Heatmap binning hides nuance for tiny sessions (3 topics, 10 questions) | Each topic-cell hover/click still shows raw numbers; the cards below the heatmap have full detail. The grid is a summary, not the source of truth |
| Code-context loading fails when the user moves the runner to a different machine than where the artifact was generated | The degradation note (`(file not available at $path)`) preserves the quiz flow. Adding a "package code into the artifact itself" option is a v0.3.0 conversation |
| The fade transition feels slow on a fast keyboard-driven user | `prefers-reduced-motion` zeros it. A future shortcut to bypass for power users can be added if anyone asks |

## 12. Open questions

None remain in scope. Brainstorming locked every binary choice.

## 13. Out-of-scope follow-ups (carry-forward to a future spec)

- A "Quick review mode" — show prior session's results without re-taking
- Diff view for `blast_radius` questions (highlight changed files in the code panel)
- Per-question time tracking (added to history db, surfaced on results)
- Embedding the actual source into the artifact so the runner needs no filesystem access
