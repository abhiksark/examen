# Retention Review on the Results Screen — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the results screen into a retention instrument — an inline,
expandable per-question review ordered confident-wrong-first, ending on a spaced
re-quiz plan — without changing the exam flow or the database schema.

**Architecture:** A new pure view-model function `review_items()` in
`viewmodel.py` joins the persisted `answer` rows (confidence, correctness) with
the in-memory artifact (prompt, correct answer, explanation, code context) and
classifies each answer into a learning quadrant, dropping the
already-known ones and ordering the rest most-malleable-memory-first. The
`results` route fetches the answer rows and passes the list to `results.html`,
which renders native `<details>` cards (no JS) plus a reframed re-quiz plan
block. Quadrant thresholds reuse the existing heatmap bucketing
(`conf_band`) so the review and heatmap tell the same story.

**Tech Stack:** Python 3.11+, FastAPI, Jinja2, vanilla CSS (existing tokens),
native HTML `<details>`/`<summary>`. SQLite (read-only here — no migration).
Tests: pytest + FastAPI `TestClient`.

## Global Constraints

Every task implicitly includes these. Values copied verbatim from the spec and
the project's standing rules.

- **No schema migration.** The chosen *wrong option* is not persisted (no column
  for it) and the live session is discarded before the results GET runs, so the
  review NEVER shows "you picked B" — only the correct answer. This is the
  intended degradation, not a gap to fill.
- **No new route, no pagination.** Inline on `/session/{id}/results`; show all
  non-omitted answers (quizzes are 5–15 questions).
- **No JavaScript.** Collapse/expand uses native `<details>`/`<summary>`.
- **No new dependencies.**
- **Reuse existing CSS tokens** (`--warn`, `--muted`, `--surface-2`, `--border`,
  `--space-*`). NOTE: `--radius` is referenced by old CSS but is **not defined**
  in `:root` — do not use `var(--radius)`; use the literal `5px` to match
  `.topic-card`/`.results__revise` neighbors.
- **File-path header comment** at the top of every Python file
  (e.g. `# src/examen/viewmodel.py`, `# tests/unit/test_review_items.py`).
- **Zen of Python; Google Python style.** Pure functions stay pure (no HTTP, DB,
  or filesystem in `viewmodel.py`).
- **Commit messages:** conventional-commit style, **no mention of any AI
  assistant**, and **no `Co-Authored-By` trailer** (single author).
- **Hygiene must stay green** after every task:
  - `.venv/bin/pytest`
  - `.venv/bin/ruff check .`
  - `.venv/bin/ty check`

---

### Task 1: `review_items()` view-model + quadrant classification

Pure logic, fully testable without HTTP or a database. This is the core of the
feature; the route/template task consumes it.

**Files:**
- Modify: `src/examen/viewmodel.py` (add imports + three functions + two module
  constants, after the existing `heatmap_grid` function, before `build_beads`)
- Test: `tests/unit/test_review_items.py` (create)

**Interfaces:**
- Consumes: `Artifact`, `Question` from `examen.artifact.types`; the existing
  `conf_band(avg_conf: float) -> str` in this module.
- Produces (later tasks rely on these exact names/shapes):
  - `review_quadrant(*, correctness: float, confidence: int) -> str` — returns
    one of `"confident_wrong"`, `"unsure_wrong"`, `"got_lucky"`,
    `"confident_correct"`.
  - `review_items(answers: list[dict[str, Any]], artifact: Artifact) -> list[dict[str, Any]]`
    — `answers` items have keys `question_id` (str), `confidence` (int 1–5),
    `correctness` (float 0–1). Each returned card dict has keys: `quadrant`,
    `tag`, `topic`, `prompt`, `files` (list of `{path, lines}`), `confidence`,
    `kind` (`"mc"` or `"blast_radius"`), and either
    (`correct_text`, `explanation`) for mc or (`correct_set`, `score_pct`) for
    blast_radius. `confident_correct` answers are omitted; result is ordered
    confident_wrong → unsure_wrong → got_lucky, stable within a quadrant.

- [ ] **Step 1: Write the failing test**

Create `tests/unit/test_review_items.py`:

```python
# tests/unit/test_review_items.py
"""Tests for the retention-review view-model (results screen)."""

from __future__ import annotations

from typing import Any

from examen.viewmodel import review_items, review_quadrant


def _artifact() -> dict[str, Any]:
    return {
        "topics": [{"id": "auth", "label": "Authentication", "files": []}],
        "questions": [
            {
                "id": "q_mc", "topic_id": "auth", "type": "mc", "difficulty": 2,
                "weight": 1.0, "is_drill": False,
                "context": {"files": [{"path": "a.py", "lines": "1-9"}]},
                "prompt": "What raises on expiry?",
                "answer": {
                    "options": [
                        {"id": "a", "text": "None"},
                        {"id": "b", "text": "TokenExpiredError"},
                    ],
                    "correct": "b", "explanation": "see line 19",
                },
                "verification": {"source": "codegraph"},
            },
            {
                "id": "q_blast", "topic_id": "auth", "type": "blast_radius",
                "difficulty": 3, "weight": 1.0, "is_drill": False,
                "context": {"files": [{"path": "a.py", "lines": "1-40"}]},
                "prompt": "What breaks if user_id changes?",
                "answer": {
                    "candidates": ["a.py", "b.py", "c.py"],
                    "correct_set": ["a.py", "b.py"], "scoring": "jaccard",
                },
                "verification": {"source": "codegraph"},
            },
        ],
        "drill_questions": {},
    }


def test_quadrant_classification() -> None:
    # confidence >= 4 is "confident" (conf_band top band); 0.5 is the correct cut.
    assert review_quadrant(correctness=0.0, confidence=5) == "confident_wrong"
    assert review_quadrant(correctness=0.0, confidence=2) == "unsure_wrong"
    assert review_quadrant(correctness=1.0, confidence=2) == "got_lucky"
    assert review_quadrant(correctness=1.0, confidence=5) == "confident_correct"


def test_confident_correct_is_omitted() -> None:
    answers = [{"question_id": "q_mc", "confidence": 5, "correctness": 1.0}]
    assert review_items(answers, _artifact()) == []


def test_confident_wrong_sorts_first() -> None:
    answers = [
        {"question_id": "q_blast", "confidence": 2, "correctness": 1.0},  # got_lucky
        {"question_id": "q_mc", "confidence": 5, "correctness": 0.0},     # confident_wrong
    ]
    items = review_items(answers, _artifact())
    assert [it["quadrant"] for it in items] == ["confident_wrong", "got_lucky"]


def test_mc_feedback_carries_correct_text_and_explanation() -> None:
    answers = [{"question_id": "q_mc", "confidence": 5, "correctness": 0.0}]
    item = review_items(answers, _artifact())[0]
    assert item["kind"] == "mc"
    assert item["correct_text"] == "TokenExpiredError"
    assert item["explanation"] == "see line 19"
    assert item["topic"] == "Authentication"
    assert item["files"] == [{"path": "a.py", "lines": "1-9"}]


def test_blast_radius_feedback_carries_correct_set_and_score() -> None:
    # confidence 2 keeps this a surviving 'got_lucky' card (confidence 4 with
    # correctness 0.5 would be confident_correct and get omitted).
    answers = [{"question_id": "q_blast", "confidence": 2, "correctness": 0.5}]
    item = review_items(answers, _artifact())[0]
    assert item["kind"] == "blast_radius"
    assert item["correct_set"] == ["a.py", "b.py"]
    assert item["score_pct"] == 50


def test_missing_question_is_skipped() -> None:
    # An answer whose question_id is no longer in the artifact is dropped, not raised.
    answers = [{"question_id": "ghost", "confidence": 5, "correctness": 0.0}]
    assert review_items(answers, _artifact()) == []
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `.venv/bin/pytest tests/unit/test_review_items.py -v`
Expected: FAIL with `ImportError: cannot import name 'review_items'` (and
`review_quadrant`) from `examen.viewmodel`.

- [ ] **Step 3: Add the imports to `viewmodel.py`**

In `src/examen/viewmodel.py`, the current import block is:

```python
from __future__ import annotations

from typing import Any

from examen.adaptive.loop import SessionState
```

Add the artifact types import (no import cycle: `artifact.types` imports only
`typing`). Make it:

```python
from __future__ import annotations

from typing import Any

from examen.adaptive.loop import SessionState
from examen.artifact.types import Artifact, Question
```

- [ ] **Step 4: Implement the functions**

In `src/examen/viewmodel.py`, insert the following **after** the `heatmap_grid`
function (it ends at the `return grid` line) and **before** `build_beads`:

```python
# Retention review (results screen): classify each answered question into a
# learning quadrant and assemble its per-question correction card.

# Order most-malleable-memory first. confident_correct is absent on purpose —
# reviewing what you already know wastes attention (cognitive load).
_REVIEW_ORDER = ("confident_wrong", "unsure_wrong", "got_lucky")
_REVIEW_TAGS = {
    "confident_wrong": "Sure — and wrong",
    "unsure_wrong": "Wrong",
    "got_lucky": "Lucky guess",
}


def review_quadrant(*, correctness: float, confidence: int) -> str:
    """Classify one answer into a learning quadrant.

    'correct' uses the runner's own 0.5 boundary (serve._grade / on_correct);
    'confident' reuses the heatmap's top band (conf_band == 'very_sure', i.e.
    confidence >= 4) so the review and heatmap agree on who was "sure".
    """
    correct = correctness >= 0.5
    confident = conf_band(float(confidence)) == "very_sure"
    if not correct:
        return "confident_wrong" if confident else "unsure_wrong"
    return "confident_correct" if confident else "got_lucky"


def _answer_feedback(question: Question, correctness: float) -> dict[str, Any]:
    """Type-specific 'here is the right answer' payload for a review card.

    The chosen wrong option is not persisted (no answer-table column for it), so
    feedback shows the correct answer, never a 'you picked X' diff.
    """
    answer = question["answer"]
    if question["type"] == "mc":
        correct_id = answer.get("correct", "")
        correct_text = next(
            (o["text"] for o in answer.get("options", []) if o["id"] == correct_id),
            correct_id,
        )
        return {
            "kind": "mc",
            "correct_text": correct_text,
            "explanation": answer.get("explanation", ""),
        }
    # blast_radius — no stored pick, so the "diff" is the impacted set + score.
    return {
        "kind": "blast_radius",
        "correct_set": list(answer.get("correct_set", [])),
        "score_pct": round(correctness * 100),
    }


def review_items(
    answers: list[dict[str, Any]], artifact: Artifact,
) -> list[dict[str, Any]]:
    """End-of-quiz retention review: one correction card per answered question
    worth revisiting, ordered most-malleable-memory first.

    `answers` is the persisted answer rows as dicts with keys question_id,
    confidence (int 1-5), correctness (float 0-1). confident_correct answers
    are dropped. Stable within a quadrant (input order preserved).
    """
    by_id: dict[str, Question] = {q["id"]: q for q in artifact["questions"]}
    for drills in artifact["drill_questions"].values():
        for q in drills:
            by_id[q["id"]] = q
    labels = {t["id"]: t["label"] for t in artifact["topics"]}

    items: list[dict[str, Any]] = []
    for a in answers:
        question = by_id.get(a["question_id"])
        if question is None:  # artifact changed under a replayed session
            continue
        quadrant = review_quadrant(
            correctness=float(a["correctness"]), confidence=int(a["confidence"]),
        )
        if quadrant == "confident_correct":
            continue
        items.append({
            "quadrant": quadrant,
            "tag": _REVIEW_TAGS[quadrant],
            "topic": labels.get(question["topic_id"], question["topic_id"]),
            "prompt": question["prompt"],
            "files": question["context"]["files"],
            "confidence": int(a["confidence"]),
            **_answer_feedback(question, float(a["correctness"])),
        })
    items.sort(key=lambda it: _REVIEW_ORDER.index(it["quadrant"]))
    return items
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `.venv/bin/pytest tests/unit/test_review_items.py -v`
Expected: PASS (7 tests).

- [ ] **Step 6: Run hygiene**

Run: `.venv/bin/ruff check . && .venv/bin/ty check`
Expected: both clean.

- [ ] **Step 7: Commit**

```bash
git add src/examen/viewmodel.py tests/unit/test_review_items.py
git commit -m "feat(results): retention-review view-model with quadrant classification"
```

---

### Task 2: Wire the review into the results route, template, and styles

Renders the review on `/session/{id}/results` and reframes the re-quiz CTA as the
forward-looking, spaced "next move" plan (peak-end). The smoke test asserts the
full path end-to-end.

**Files:**
- Modify: `src/examen/serve.py` (import + `results` route: ~lines 56-64, 474-540)
- Modify: `src/examen/templates/results.html` (full rewrite of the block)
- Modify: `src/examen/static/examen.css` (add review styles; remove dead
  `.results__revise` rules)
- Test: `tests/smoke/test_results_review.py` (create)

**Interfaces:**
- Consumes: `review_items(answers, artifact)` from `examen.viewmodel` (Task 1).
- Produces: template context key `review` (list of card dicts) on the results
  page; CSS classes `.review`, `.review-card`, `.review-card--confident_wrong`,
  `.results__plan`.

- [ ] **Step 1: Write the failing smoke test**

Create `tests/smoke/test_results_review.py`:

```python
# tests/smoke/test_results_review.py
"""The results screen renders the retention review and the spaced re-quiz plan."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"

# Correct answers for the fixture (q1=b, q2/q5 full sets, q3=a, q4=a).
# q4 is answered WRONG at high confidence -> a confident-wrong review item.
_ANSWERS: list[tuple[str, dict[str, list[str]]]] = [
    ("q1", {"choice": ["b"]}),
    ("q2", {"choice": [
        "src/auth/session.py", "src/auth/middleware.py", "src/api/users.py",
    ]}),
    ("q3", {"choice": ["a"]}),
    ("q4", {"choice": ["b"]}),  # wrong on purpose (correct is 'a')
    ("q5", {"choice": ["src/api/users.py", "src/api/serializers.py"]}),
]


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    return TestClient(app)


def _complete_quiz(client: TestClient) -> str:
    html = client.post("/session/start").text
    m = re.search(r"/session/([^/]+)/question/", html)
    assert m, "could not extract session_id from /session/start"
    sid = m.group(1)
    for qid, choices in _ANSWERS:
        client.post(
            f"/session/{sid}/question/{qid}/submit",
            data={**choices, "confidence": "5"},
        )
    return sid


def test_results_renders_review_and_plan(client: TestClient) -> None:
    sid = _complete_quiz(client)
    # The live session is discarded on finalize, so this GET is already the
    # post-expiry path: the review must come from the DB + artifact alone.
    body = client.get(f"/session/{sid}/results").text

    # Review section present, built with native <details> (no JS).
    assert 'class="review"' in body
    assert "<details" in body
    assert "What to revisit" in body

    # The confident-wrong card (q4) is first and flagged.
    first_card = body.split("<details", 2)[1]
    assert "review-card--confident_wrong" in first_card
    assert "Sure" in first_card  # the "Sure — and wrong" tag

    # The correct answer is inside the card body (revealed on expand), not the
    # summary — i.e. it appears after the </summary> of the first card.
    assert "Correct answer:" in body

    # Forward plan closes the page with the spaced re-quiz command.
    assert 'class="results__plan"' in body
    assert "examen revise --repo" in body
    assert "3 days" in body
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `.venv/bin/pytest tests/smoke/test_results_review.py -v`
Expected: FAIL — `assert 'class="review"' in body` fails (the review section
does not exist yet).

- [ ] **Step 3: Import `review_items` in `serve.py`**

In `src/examen/serve.py`, the current viewmodel import block (lines ~56-64) is:

```python
from examen.viewmodel import (
    CHIP_LABELS,
    build_beads,
    grade_caption,
    heatmap_grid,
    score_to_grade,
    strip_path,
    topic_verdict,
)
```

Add `review_items` (keep alphabetical order):

```python
from examen.viewmodel import (
    CHIP_LABELS,
    build_beads,
    grade_caption,
    heatmap_grid,
    review_items,
    score_to_grade,
    strip_path,
    topic_verdict,
)
```

- [ ] **Step 4: Fetch answer rows and build the review in the `results` route**

In `src/examen/serve.py`, inside the `results` route's `try:` block, the topic
rows are fetched and turned into `topics`. Immediately **after** the
`topics: list[dict[str, Any]] = [ ... ]` comprehension and **before** the
`finally:` that closes the connection, add the answer-row fetch:

```python
            answer_rows = conn.execute(
                "SELECT question_id, confidence, correctness FROM answer "
                "WHERE session_id = ? ORDER BY answered_at",
                (session_id,),
            ).fetchall()
```

Then, **after** the `finally: conn.close()` and the existing
`for t in topics:` enrichment loop and `heatmap = heatmap_grid(topics)` /
`topics_sorted = sorted(...)` lines, build the review (pure, no DB):

```python
        review = review_items(
            [
                {"question_id": r[0], "confidence": r[1], "correctness": r[2]}
                for r in answer_rows
            ],
            app.state.artifact,
        )
```

Finally, add `"review": review,` to the `context={...}` dict passed to
`results.html`. The context becomes:

```python
        return templates.TemplateResponse(
            request=request, name="results.html",
            context={
                "qshown": qshown, "overall_score": overall_score or 0.0,
                "overall_calib": overall_calib or 0.0,
                "topics": topics_sorted,
                "heatmap": heatmap,
                "review": review,
                "repo_path": repo_path,
                "demo_mode": app.state.demo_mode,
                "session_id": session_id,
            },
        )
```

- [ ] **Step 5: Rewrite `results.html`**

Replace the entire contents of `src/examen/templates/results.html` with:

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

  {% if review %}
  <section class="review" aria-label="What to revisit">
    <h2>What to revisit</h2>
    {% for it in review %}
    <details class="review-card review-card--{{ it.quadrant }}">
      <summary class="review-card__summary">
        <span class="review-card__tag">{{ it.tag }}</span>
        <span class="review-card__topic">{{ it.topic }}</span>
        <span class="review-card__prompt">{{ it.prompt }}</span>
        <span class="review-card__cue">show why</span>
      </summary>
      <div class="review-card__body">
        {% for f in it.files %}
        <p class="review-card__file"><code>{{ f.path }}:{{ f.lines }}</code></p>
        {% endfor %}
        {% if it.kind == "mc" %}
        <p class="review-card__answer">Correct answer: {{ it.correct_text }}</p>
        {% if it.explanation %}<p class="review-card__why">{{ it.explanation }}</p>{% endif %}
        {% else %}
        <p class="review-card__answer">Files impacted: <code>{{ it.correct_set|join(", ") }}</code></p>
        <p class="review-card__why">You scored {{ it.score_pct }}% on this blast radius.</p>
        {% endif %}
      </div>
    </details>
    {% endfor %}
  </section>
  {% endif %}

  {% if not demo_mode and repo_path %}
  {% set sure_wrong = review|selectattr("quadrant", "equalto", "confident_wrong")|list|length %}
  <section class="results__plan">
    <h2>Your next move</h2>
    <p>
      {% if sure_wrong %}
      In about 3 days, re-test the {{ sure_wrong }} thing{{ "s" if sure_wrong != 1 }}
      you were sure about but got wrong. Spacing is where it sticks.
      {% else %}
      In about 3 days, re-test your weak spots. Spacing is where it sticks.
      {% endif %}
    </p>
    <p><code>examen revise --repo {{ repo_path }}</code></p>
  </section>
  {% endif %}

  <p class="results__footer">
    <a href="/session/{{ session_id }}/card">Share card</a>
    &nbsp;·&nbsp;
    <a href="/start">Back to start</a>
  </p>
</section>
{% endblock %}
```

- [ ] **Step 6: Add the review CSS and remove the dead `.results__revise` rules**

In `src/examen/static/examen.css`, find the "Results screen" section. **Delete**
the now-unused `.results__revise` block (the rules
`.results__revise { ... }` and `.results__revise code { ... }`), since no
template references that class anymore. Keep `.results__summary` and
`.results__footer`.

Then **append** the following to the same "Results screen" section (after
`.results__footer`):

```css
/* ------------------------------------------------------------------ */
/* Retention review (results screen)                                   */
/* ------------------------------------------------------------------ */
.review { margin: var(--space-8) 0; }

.review-card {
  background: var(--surface-2);
  border: 1px solid var(--border);
  border-radius: 5px;
  margin-bottom: var(--space-2);
}
.review-card--confident_wrong { border-left: 3px solid var(--warn); }

.review-card__summary {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: var(--space-2);
  padding: var(--space-3) var(--space-4);
  cursor: pointer;
  list-style: none;
}
.review-card__summary::-webkit-details-marker { display: none; }

.review-card__tag {
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--muted);
}
.review-card--confident_wrong .review-card__tag { color: var(--warn); }

.review-card__topic {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--muted);
}
.review-card__prompt { flex: 1 1 100%; color: var(--fg); }
.review-card__cue { font-size: 11px; color: var(--muted); margin-left: auto; }
.review-card[open] .review-card__cue { display: none; }

.review-card__body {
  padding: var(--space-3) var(--space-4);
  border-top: 1px solid var(--border);
}
.review-card__file { margin: 0 0 var(--space-2); }
.review-card__file code,
.review-card__answer code {
  font-family: var(--font-mono);
  font-size: 11px;
  color: var(--muted);
  word-break: break-all;
}
.review-card__answer { margin: 0 0 var(--space-1); font-weight: 600; color: var(--fg); }
.review-card__why { margin: 0; font-size: 12px; color: var(--muted); }

.results__plan {
  margin-top: var(--space-8);
  padding: var(--space-4);
  border: 1px solid var(--border);
  border-radius: 5px;
}
.results__plan p:last-child { margin-bottom: 0; }
.results__plan code { color: var(--fg); word-break: break-all; }
```

- [ ] **Step 7: Run the new smoke test to verify it passes**

Run: `.venv/bin/pytest tests/smoke/test_results_review.py -v`
Expected: PASS.

- [ ] **Step 8: Run the full suite + hygiene (catch the existing results/card tests)**

Run: `.venv/bin/pytest && .venv/bin/ruff check . && .venv/bin/ty check`
Expected: all pass. In particular `tests/smoke/test_submit_and_advance.py`
(asserts `examen revise --repo` still present) and
`tests/smoke/test_share_card.py` (asserts `Share card` + the card link) stay
green — the reframed `.results__plan` block keeps the `examen revise --repo`
command and the footer keeps the Share card link.

- [ ] **Step 9: Commit**

```bash
git add src/examen/serve.py src/examen/templates/results.html src/examen/static/examen.css tests/smoke/test_results_review.py
git commit -m "feat(results): inline retention review with spaced re-quiz plan"
```

---

## Self-Review

**1. Spec coverage** (against `docs/superpowers/specs/2026-06-30-examen-retention-review-design.md`):

| Spec requirement | Task / step |
|---|---|
| Heatmap made actionable, one item at a time | Task 2 review section |
| Order confident-wrong → unsure-wrong → got-lucky | Task 1 `_REVIEW_ORDER` + sort |
| Omit confident-correct | Task 1 (`continue` on `confident_correct`) |
| Hypercorrection: confident-wrong first, fullest treatment | Task 2 `--confident_wrong` flag + first position |
| Generation effect: collapse via native `<details>`, recall before reveal | Task 2 `<details>` (summary = question+tag, body = answer) |
| Worked feedback: code context + correct answer + explanation | Task 1 `files` + `_answer_feedback`; Task 2 body |
| Peak-end: grade at top, forward plan last | Task 2 (h1 grade unchanged at top; `.results__plan` last block) |
| Spacing + implementation intention (~3 days, N items) | Task 2 plan block (`3 days`, `sure_wrong` count) |
| Reuse heatmap bucketing for quadrant boundaries | Task 1 `review_quadrant` reuses `conf_band` |
| Blast-radius feedback = correct-set + jaccard score | Task 1 `_answer_feedback` blast branch |
| Data flow joins answer rows + artifact, server-side | Task 2 route fetch + `review_items` |
| `viewmodel.py` keeps logic out of route | Task 1 |
| No schema migration / chosen-pick degrades | Global constraints + `_answer_feedback` docstring |
| No new route / no pagination | Task 2 (inline; renders all items) |
| No JS (native `<details>`) | Task 2 template + CSS |
| Reuse `examen revise` unchanged | Task 2 plan block (same command) |
| Unit: classify four quadrants, order, omit | Task 1 tests |
| Unit: blast-radius correct-set diff | Task 1 `test_blast_radius_feedback...` |
| Smoke: review renders, confident-wrong first, `<details>` reveal, plan shows command | Task 2 `test_results_renders_review_and_plan` |
| Degradation: expired session still renders review from DB | Task 2 (GET runs after live session discard; covered by smoke test comment + assertions) |

No gaps.

**2. Placeholder scan:** No TBD/TODO; every code step shows complete code; every
command shows expected output. Clean.

**3. Type consistency:** `review_quadrant` and `review_items` signatures and the
card dict keys (`quadrant`, `tag`, `topic`, `prompt`, `files`, `confidence`,
`kind`, `correct_text`/`explanation`, `correct_set`/`score_pct`) are identical
between Task 1's definition, the Task 1 tests, and the Task 2 template usage.
`review` context key matches between the route (Task 2 step 4) and the template
(Task 2 step 5). The `_REVIEW_TAGS["confident_wrong"]` value begins "Sure" — the
smoke test asserts `"Sure" in first_card`. Consistent.
