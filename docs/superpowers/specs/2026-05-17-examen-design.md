# Examen — Design Spec

**Status:** Draft (brainstorming output, pre-implementation)
**Date:** 2026-05-17
**Author:** Abhik Sarkar

---

## Overview

### The problem

AI-assisted development (Claude Code, Cursor, Copilot) lets you ship code at speeds
that outrun your understanding. You merge a 400-line diff that you skimmed once;
two weeks later, in a code review or an incident, you discover you can't actually
explain how it works. The shipping velocity is real. The understanding gap is also
real, and largely invisible — until it bites.

Existing tools test the **code**: unit tests, type checkers, linters, CI. None test
the **developer's understanding** of what shipped. The Dunning–Kruger blind spot is
silent: you don't know what you don't know.

### The solution

**Examen** is a self-administered quiz tool for the code you (and your AI) just
wrote. It reads a codebase, generates an adaptive questionnaire grounded in the
code's actual structure, asks you questions one at a time with a forced confidence
rating, and produces a two-channel heatmap showing **what you know** and **what you
think you know but don't**.

The name is taken from the Ignatian *examen* — a daily ritual of structured
self-examination. The conceptual fit is exact: review what you noticed, missed,
and learned, repeatably.

---

## Goals and non-goals

### v1 goals

- Quiz the developer on a defined slice of code: `diff`, `path`, or whole `repo`.
- Generate questions grounded in **provable graph facts**, not LLM guesses.
- Capture **confidence before answer** to measure calibration, not just correctness.
- Score with a Brier-style rule that punishes overconfidence.
- Adapt mid-session by drilling on missed topics to find each topic's floor of
  understanding.
- Persist results longitudinally across all repos, with **stable topic identity**
  across sessions so trends are meaningful.
- Render a two-channel heatmap (correctness × miscalibration) at the end of each
  session.

### v1 non-goals (deferred)

- **Predict-output question type** — deferred to v2 alongside a real sandbox.
  LLM-projected expected output is not trustworthy enough to ship without
  execution.
- **Team / multi-user mode** — single-user, single-machine in v1.
- **Cross-repo dashboard UI** — the SQL queries exist in v1, the dashboard view
  doesn't.
- **Git rename detection** for topic stability — refactor-induced churn is
  documented and accepted.
- **Adversarial cheat detection** — the tool is self-honesty assistive; copying
  questions into another LLM defeats it by design.

---

## Architecture

Three components, two artifacts, one dependency.

```
┌─────────────────────────────────────────────────────────────────┐
│  Generator   (Claude Code skill: examen)                        │
│                                                                  │
│  Input:  mode (diff | path <p> | repo) + target repo            │
│  Calls:  code-review-graph MCP tools                             │
│           (search, impact, callers, files, communities)         │
│  LLM:    authors question prose using graph facts as ground     │
│          truth (Claude, via Claude Code)                        │
│  Output: quiz-<uuid>.json  (the quiz artifact)                  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼  hands off
┌─────────────────────────────────────────────────────────────────┐
│  Runner      (Python + FastAPI + SQLite + htmx)                 │
│                                                                  │
│  `examen serve <quiz.json>` → opens browser at localhost         │
│  Reads:  quiz-<uuid>.json                                       │
│  Reads:  .code-review-graph/codegraph.db (verification)         │
│  Writes: ~/.examen/history.db (longitudinal results)            │
│  Renders: question-by-question UI, confidence slider, then      │
│           heatmap + score + drill-down on completion             │
│                                                                  │
│  HARD RULE: never calls an LLM, never makes network requests.   │
└─────────────────────────────────────────────────────────────────┘

Dependency: tirth8205/code-review-graph (pip, MCP server,
            SQLite-backed, Leiden community detection)
            initialized via `code-review-graph build` per repo.
```

### Why this shape

- **Generator owns LLM cost.** Runs once per quiz, never again.
- **Runner is deterministic.** Pure Python + SQLite + codegraph reads. Reproducible
  scoring; works offline; testable without an LLM in the loop.
- **The artifact is the contract.** Anyone could write a different generator
  (manual, GPT, custom) and the runner works unchanged.
- **Codegraph is infrastructure.** We depend on it, we don't ship it. The
  generator queries it via MCP; the runner queries the same SQLite DB directly
  for re-verification.

### Why code-review-graph specifically

[`tirth8205/code-review-graph`](https://github.com/tirth8205/code-review-graph) was
chosen over alternatives (`colbymchenry/codegraph`, `CodeGraphContext`, `graphify`,
`anvanster/codegraph`) for four reasons:

1. **Built-in Leiden community detection** — exact algorithmic fit for our
   topic-drilling adaptive loop. No alternative ships this.
2. **Python-native** (`pip install code-review-graph`) — the runner can import the
   library directly; no subprocess shelling.
3. **28 MCP tools including `get_impact_radius_tool`** — blast-radius answer keys
   come directly from the graph; the LLM only authors prose.
4. **Mature** — 16.6k stars, v2.3.3, active release cadence. Already installed
   in the dev environment.

The strict invariant: the runner never calls an LLM. The codegraph is the only
external dependency, accessed read-only.

---

## The quiz artifact (schema v1)

The artifact is the contract between generator and runner. The runner trusts it
absolutely. It must carry every fact the runner needs to render, score, and
adapt — and nothing it doesn't.

### Top-level shape

```jsonc
{
  "schema_version": 1,
  "quiz_id": "01HXY...uuid",
  "generated_at": "2026-05-17T10:30:00Z",
  "generator": {
    "model": "claude-opus-4-7",
    "codegraph_version": "2.3.3",
    "skill_version": "0.1.0"
  },
  "repo": {
    "root": "/home/abhik/Projects/foo",
    "commit": "a1b2c3d",
    "branch": "main",
    "dirty": false
  },
  "mode": {
    "kind": "diff",                    // "diff" | "path" | "repo"
    "params": { "base": "main", "since_commits": 5 }
  },
  "topics": [
    {
      "id": "auth",
      "label": "Authentication & sessions",
      "files": ["src/auth/session.py", "src/auth/middleware.py"],
      "leiden_community_id": 3
    }
  ],
  "questions": [ /* see below */ ],
  "drill_questions": { /* topic_id → [question, ...] */ }
}
```

- **Topics come from Leiden community detection on the call graph** — stable
  structural clusters, not directory names.
- **`commit` + `dirty` flag** lets the runner detect "code changed since this
  quiz was generated" and warn the user (see Error Handling).
- **`drill_questions` is pre-baked, not lazy.** Generated once at quiz creation
  so the runner stays LLM-free. Larger artifact, but the trust gain dominates.

### Per-question structure

```jsonc
{
  "id": "q_01HXY...",
  "topic_id": "auth",
  "type": "blast_radius",              // "mc" | "blast_radius"
  "difficulty": 3,                     // 1-5
  "weight": 1.0,                       // scoring weight; drills can be 0.5
  "is_drill": false,
  "context": {
    "files": [
      { "path": "src/auth/session.py", "lines": "12-48" }
    ],
    "preamble": "Consider the `refresh_token()` function below..."
  },
  "prompt": "If we changed `Session.user_id` from int to UUID, which of these files would need code changes?",
  "answer": { /* varies by type */ },
  "verification": {
    "source": "codegraph",              // "codegraph" | "llm_projected"
    "queries": [
      { "tool": "get_impact_radius_tool",
        "args": { "symbol": "Session.user_id", "depth": 2 } }
    ]
  }
}
```

The `verification` block lets the runner re-run the same codegraph query at
quiz-time and compare to the baked answer, flagging drift if the code changed
between generate and serve.

### Per-type answer shapes (v1)

**Multiple choice:**

```jsonc
"answer": {
  "options": [
    { "id": "a", "text": "Returns None if the token is expired" },
    { "id": "b", "text": "Raises TokenExpiredError" },
    { "id": "c", "text": "Refreshes silently using the refresh token" },
    { "id": "d", "text": "Logs the user out" }
  ],
  "correct": "b",
  "explanation": "See `validate_token()` line 34 — raises on expiry."
}
```

**Blast radius** — answer key comes from the graph, not the LLM:

```jsonc
"answer": {
  "candidates": [
    "src/auth/session.py",
    "src/auth/middleware.py",
    "src/api/users.py",
    "src/billing/invoice.py",          // distractor
    "src/migrations/0042.py"
  ],
  "correct_set": [                     // from get_impact_radius_tool
    "src/auth/session.py",
    "src/auth/middleware.py",
    "src/api/users.py"
  ],
  "scoring": "jaccard"                 // partial credit by set similarity
}
```

**`predict_output`** is reserved in the schema for v2 but not emitted in v1.

---

## The adaptive loop

### State per topic

```
level_T         ∈ {1..5}   current difficulty for T (starts at 2)
drilling_T      ∈ {0, 1}   1 = inside a drill on T
drill_budget    ∈ ℤ≥0      drill questions remaining (set to 2 on entry; 2 = total questions in the drill, not counting the one that triggered it)
drill_ceiling   ∈ {1..5}   level at which T was last missed; drill exits if user recovers back to this level
miscalib_T      ∈ ℝ        running signed overconfidence score for T (weight-adjusted)
```

### Selection rule

```
if any topic T has drilling_T = 1 and drill_budget > 0:
    pick next drill question for T at level_T
else:
    pick next baseline question for the topic with lowest coverage so far,
    at level = level_T
```

Baseline rotates across topics so the heatmap fills evenly. Drilling is depth-first
within a topic. A session ends when the configured question budget is spent, or
every touched topic has hit a floor.

### Update rules

```
On correct:
    if drilling_T:
        level_T += 1
        if level_T >= drill_ceiling or drill_budget == 0:
            drilling_T = 0       (recovered to or past the missed level)
    else:
        level_T = min(level_T + 1, 5)   (baseline escalation)

On wrong:
    if not drilling_T:
        drill_ceiling = level_T
        drilling_T = 1
        drill_budget = 2
        level_T = max(level_T - 1, 1)   (drop a notch, then drill there)
    else:
        drill_budget -= 1
        level_T = max(level_T - 1, 1)
        if level_T == 1 or drill_budget == 0:
            drilling_T = 0       (floor found)
```

The diagnostic outcome of a drill is the `floor_difficulty` recorded for the
topic in `topic_session`: the lowest level at which the user answered correctly
during the drill, or 0 if they never recovered.

The point of drilling is not punishment — it's **finding the floor**: the lowest
difficulty at which the user still answers correctly in this topic. That floor
is the diagnostic.

### Confidence scoring

Confidence is captured **before** the answer is revealed and **server-locked**
once committed — no going back to adjust after seeing the options.

```
correctness  ∈ [0, 1]              # 1 for MC exact; jaccard for blast-radius
confidence   ∈ {1, 2, 3, 4, 5}     # user input
conf_norm    = (confidence - 1) / 4    ∈ [0, 1]
weight       ∈ ℝ>0                 # from artifact; default 1.0, drills 0.5

# Brier-style per-question score (unweighted)
brier        = 1 - (correctness - conf_norm)²

# Weighted contribution to aggregate scores
contribution = weight * brier

# Calibration delta (signed): positive = overconfident
miscalib_d   = conf_norm - correctness
miscalib_T  += weight * miscalib_d

# Aggregates
topic_score   = Σ contribution / Σ weight  (over questions in topic)
overall_score = Σ contribution / Σ weight  (over all answered questions)
```

Drill questions carry `weight = 0.5` by convention so a series of drill misses
doesn't dominate the topic score relative to baseline questions. Generator may
override per question if the question is unusually high- or low-stakes.

Properties:

- Confident + correct  → 1.0  (full credit)
- Uncertain + correct  → 0.44 (partial; knew it but didn't trust yourself)
- Uncertain + wrong    → 1.0  (perfectly calibrated honesty)
- **Confident + wrong → 0.0**  (the punishing case — overconfidence is the bug)
- Mid + half-right     → ~0.94

The heatmap surfaces **two channels** independently:
- **Score** — correctness-weighted
- **Miscalibration** — confidence-correctness gap (signed)

A topic can be "low score" (you don't know it) or "high miscalibration" (you
think you know it but you don't). The second is the more dangerous failure mode
and is the primary diagnostic value-add of the tool.

---

## Runner UX (four screens)

### Screen 1 — Session start

Shows: repo + commit + dirty flag, mode, topics list, question budget, time
since generation, link to longitudinal history for this repo. Single CTA:
*Start quiz*.

If commit drift > 0 or `dirty == true` or `generated_at > 24h ago`, badge amber
and offer *Regenerate*.

### Screen 2 — Question (stage 1: confidence lock)

Two-pane layout. Left: source context (file paths + actual code lines from
artifact, highlighted). Right top: question prompt. Right bottom: confidence
slider (1–5).

**The "Continue to answer" button is not rendered until confidence is committed
to the server.** The answer options are not yet in the DOM.

### Screen 3 — Question (stage 2: answer)

Same context pane. Right side replaced with answer UI:
- MC: radio buttons
- Blast-radius: checklist of candidate file paths

Header shows locked confidence (read-only). Submit → 2-second feedback flash
(correct files green; wrong picks/misses red; explanation below) → auto-advance.

If the question was wrong, next question is a drill in the same topic (per the
adaptive loop). A small "drilling: auth" indicator appears in the header.

### Screen 4 — Results

- Overall score and calibration with delta vs. last session for this repo
- Topic heatmap (two channels: score bar + calibration delta cell)
- ⚠ badge on topics where `miscalib_T > 0.25` ("you don't know what you don't know")
- *Review missed questions* — list view, correct answers + explanations
- *Generate follow-up quiz on <weak topic>* — kicks off another skill invocation,
  scoped to the weak topic
- *Done — save to history*

### Stack

- **Backend:** Python 3.11+, FastAPI, uvicorn, Jinja2.
- **Frontend:** server-rendered HTML + htmx for interactivity. No build step,
  no node_modules, no JS framework.
- **Confidence lock:** enforced server-side. Stage 2 endpoint refuses to render
  options unless confidence has been POSTed for this question.

---

## Longitudinal data model (`~/.examen/history.db`)

### The topic-stability problem

Leiden community IDs are not stable across re-runs of the algorithm. If we track
topics by community ID, every session shows brand-new topics and no trend plots.

**Solution:** topic identity is keyed on the **file set** of the cluster.

```
On loading a new artifact, for each topic T:
    best_match = argmax(historical topics for this repo,
                        jaccard(T.files, historical.files))
    if jaccard ≥ 0.6:
        T inherits historical.topic_id
        update current_label
    else:
        new topic_id, stable_key = hash(T.files)
```

The 0.6 threshold is the bet — tunable later. Refactor-induced churn (file
renames, big restructures) will create new topic IDs and break trend continuity;
documented and accepted for v1.

### Schema

```sql
-- ~/.examen/history.db, schema v1
-- pure stdlib sqlite3, WAL mode, busy_timeout = 5000

CREATE TABLE schema_meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
INSERT INTO schema_meta(key, value) VALUES ('schema_version', '1');

CREATE TABLE repo (
  repo_id          INTEGER PRIMARY KEY AUTOINCREMENT,
  canonical_path   TEXT    UNIQUE NOT NULL,
  display_name     TEXT    NOT NULL,
  first_seen_at    TEXT    NOT NULL,
  last_session_at  TEXT
);

CREATE TABLE session (
  session_id              TEXT    PRIMARY KEY,
  repo_id                 INTEGER NOT NULL REFERENCES repo(repo_id),
  commit_sha              TEXT    NOT NULL,
  branch                  TEXT,
  mode_kind               TEXT    NOT NULL,
  mode_params_json        TEXT    NOT NULL,
  artifact_path           TEXT    NOT NULL,
  generator_model         TEXT    NOT NULL,
  codegraph_version       TEXT    NOT NULL,
  generated_at            TEXT    NOT NULL,
  started_at              TEXT,
  completed_at            TEXT,
  total_questions_shown   INTEGER,
  overall_score           REAL,
  overall_calibration     REAL
);
CREATE INDEX idx_session_repo_time ON session(repo_id, started_at DESC);

CREATE TABLE topic (
  topic_id        INTEGER PRIMARY KEY AUTOINCREMENT,
  repo_id         INTEGER NOT NULL REFERENCES repo(repo_id),
  stable_key      TEXT    NOT NULL,
  current_label   TEXT    NOT NULL,
  UNIQUE(repo_id, stable_key)
);

CREATE TABLE topic_session (
  session_id              TEXT    NOT NULL REFERENCES session(session_id),
  topic_id                INTEGER NOT NULL REFERENCES topic(topic_id),
  questions_count         INTEGER NOT NULL,
  topic_score             REAL    NOT NULL,
  topic_calibration       REAL    NOT NULL,
  floor_difficulty        INTEGER,
  cluster_file_set_json   TEXT    NOT NULL,
  PRIMARY KEY (session_id, topic_id)
);

CREATE TABLE answer (
  session_id            TEXT    NOT NULL REFERENCES session(session_id),
  question_id           TEXT    NOT NULL,
  topic_id              INTEGER NOT NULL REFERENCES topic(topic_id),
  question_type         TEXT    NOT NULL,
  difficulty            INTEGER NOT NULL,
  is_drill              INTEGER NOT NULL,
  confidence            INTEGER NOT NULL,
  correctness           REAL    NOT NULL,
  score                 REAL    NOT NULL,
  miscalibration_delta  REAL    NOT NULL,
  shown_at              TEXT    NOT NULL,
  answered_at           TEXT    NOT NULL,
  PRIMARY KEY (session_id, question_id)
);
CREATE INDEX idx_answer_topic ON answer(topic_id, answered_at);
```

### Killer queries

- **Per-repo trend** of overall score and calibration over time
- **Per-topic trend** ("are you getting better at auth?")
- **Cross-repo weakest topics** in the last 30 days
- **Never-quizzed files** — diff `topic_session.cluster_file_set_json` (union over
  sessions) against `code-review-graph`'s file inventory; `examen repo` mode
  uses this to bias toward unexplored code.

### Privacy / size

- Pure local SQLite, single file. No telemetry, no network.
- ~5 KB per session; 100 sessions ≈ 500 KB.
- `examen prune --older-than 6mo`; default never prunes.

---

## Components, repo layout, distribution

### Deliverables

| Deliverable | What it is | How it ships |
|---|---|---|
| **`examen` Python package** | Runner: FastAPI server, htmx UI, SQLite store, scoring engine, codegraph verifier | `pip install examen` |
| **`examen` Claude Code skill** | Generator: prompts + JSON schema + MCP tool orchestration | `examen skill install` → `~/.claude/skills/examen/` |
| **Artifact schema (v1)** | JSON Schema, single source of truth | Vendored into both deliverables |

### Repo layout

```
examen/
├── pyproject.toml                       # uv/hatch, Python 3.11+, MIT
├── README.md
├── CHANGELOG.md
├── LICENSE
├── docs/
│   ├── superpowers/specs/2026-05-17-examen-design.md
│   └── artifact-schema.md
│
├── src/examen/
│   ├── __init__.py
│   ├── cli.py
│   ├── serve.py
│   ├── templates/                       # Jinja2 + htmx
│   ├── static/examen.css
│   ├── artifact/
│   │   ├── schema.json
│   │   ├── loader.py
│   │   └── verify.py
│   ├── adaptive/
│   │   ├── loop.py
│   │   └── scoring.py
│   ├── store/
│   │   ├── migrations/v1_initial.sql
│   │   ├── schema.py
│   │   ├── session.py
│   │   ├── repo.py
│   │   └── topic.py
│   └── codegraph/client.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── smoke/
│   └── fixtures/
│       ├── example_quiz_small.json
│       ├── example_quiz_drift.json
│       └── answers_*.json
│
└── skill/examen/
    ├── SKILL.md
    ├── artifact-schema.json
    ├── prompts/
    │   ├── generate_diff.md
    │   ├── generate_path.md
    │   ├── generate_repo.md
    │   └── question_authoring.md
    └── examples/example_quiz.json
```

### Boundary invariants

- **Skill never imports from `src/examen`.**
- **Runner never invokes an LLM, never makes outbound network requests.**
- Both validate against the same `schema.json`.

### Surfaces

**CLI (`examen --help`):**

```
examen serve <artifact.json>       # main verb — opens quiz in browser
examen history [--repo PATH]       # list past sessions
examen trend [--repo PATH] [--topic TOPIC]
examen prune [--older-than 6mo]
examen skill install
examen --version
```

`examen generate` is intentionally absent — generation requires an LLM and lives
in the skill. The CLI prints a helpful pointer to `/examen:generate-*` if invoked.

**Skill (in Claude Code):**

```
/examen:generate-diff [--questions N] [--base BRANCH]
/examen:generate-path <path> [--questions N]
/examen:generate-repo [--questions N]
```

Each invocation:
1. Verifies `code-review-graph` is installed and built for this repo (offers to
   run `code-review-graph build` if not).
2. Calls codegraph MCP tools to gather facts.
3. Authors questions using `prompts/`, grounded in those facts.
4. Writes `quiz-<uuid>.json` to `.examen/quizzes/` in the repo.
5. Prints: `Ready. Run: examen serve .examen/quizzes/quiz-<uuid>.json`

### Dependencies (pyproject.toml)

```toml
[project]
requires-python = ">=3.11"
dependencies = [
  "fastapi >= 0.115",
  "uvicorn[standard] >= 0.32",
  "jinja2 >= 3.1",
  "click >= 8.1",
  "pydantic >= 2.9",
  "jsonschema >= 4.23",
  "code-review-graph >= 2.3",
]

[project.optional-dependencies]
dev = ["pytest", "pytest-asyncio", "httpx", "ruff", "mypy"]
```

No React, no Tailwind, no JS build step. htmx is vendored into `src/examen/static/`
so the runner serves entirely from local files — consistent with the no-network rule.

### Versioning

- Package version (semver) — `src/examen/__init__.py`
- Skill version (semver) — top of `skill/examen/SKILL.md`
- Artifact schema version (integer) — bumped only on breaking change; older
  runners reject newer schemas with explicit error
- All three stamped into every artifact's `generator` field

---

## Error handling and edge cases

| Scenario | Rule |
|---|---|
| Schema version mismatch (newer artifact, older runner) | Reject at load with explicit message. Never partially load. |
| Codegraph not built for repo | Runner skips re-verification, amber warning at start screen; scoring proceeds using baked answer keys. Skill refuses to *generate* without the graph. |
| Stale artifact (commit drift or dirty repo) | Start screen amber banner: "Code has changed (A → B). Some blast-radius answers may be wrong. Regenerate?" |
| Codegraph re-verification disagrees with baked answer | Trust the artifact; flag the question with ⚠ in the review screen so user sees the drift. |
| User abandons mid-session | Every answer commits to history.db immediately. On `examen serve <artifact>`, the runner queries history.db for `session_id == artifact.quiz_id`; if a row exists with `completed_at IS NULL`, the start screen offers Resume / Restart / View partial. Resume picks up from `(SELECT MAX(answered_at)) + 1`. |
| Port collision | Pick next free port via `socket.bind(('', 0))`; warn if not default. |
| Empty topic clustering (tiny repo) | Skill falls back to directory-as-topic with warning baked into artifact. |
| Empty diff | Skill exits with clear message; no artifact written. |
| Not a git repo (diff mode) | Skill fails fast with explanation; path and repo modes still work. |
| Headless server (no browser) | Runner prints URL prominently before attempting to open browser. |
| Corrupt artifact JSON | Loader returns structured error pointing at file + line. Never silently degrade. |
| History DB locked | WAL mode + `busy_timeout = 5000ms`. Queued writes are fine. |
| User tries to inspect HTML for answer before stage 2 | Stage 1 HTML literally does not contain answer options; server only emits them on confidence POST. Defense in depth. |
| User cheats (copies question into another LLM) | Out of scope. Tool is self-honesty assistive, not adversarial. Documented in README. |

---

## Testing strategy

The strict generator/runner split makes the runner fully testable with frozen
artifact fixtures, no LLM involved.

**Unit (pytest):**

- `adaptive/scoring.py` — Brier scoring math across the score grid; calibration deltas
- `adaptive/loop.py` — selection rule, update rules, drill flow, end conditions
- `store/topic.py` — Jaccard matching across the threshold boundary; edge cases
- `artifact/loader.py` — schema validation; version mismatch errors
- `artifact/verify.py` — re-verification with mocked codegraph; drift detection
- `store/schema.py` — migrations idempotent; fresh-install creates v1

**Integration:**

- Load fixture artifact → script answers via FastAPI test client → assert
  final score, per-topic scores, miscalibration
- Multi-session topic stability: simulated file moves across sessions, assert
  topic IDs preserved when Jaccard ≥ 0.6 and forked otherwise
- DB migration: empty file → migrations → schema v1; idempotent on re-run

**Smoke (httpx against the FastAPI app):**

- Start screen renders given valid artifact
- Stage 1 → POST confidence → stage 2 returns options
- Stage 2 without prior confidence POST returns 4xx (lock defense)
- Results screen renders after all questions answered

**Not unit-tested:**

- The skill's LLM output. Skills are prompts; "tests" are golden-fixture runs
  against toy repos, eyeballed and frozen. Re-run quarterly to catch model drift.

**Fixtures:**

- `tests/fixtures/example_quiz_small.json` (3 topics, 5 questions, all types)
- `tests/fixtures/example_quiz_drift.json` (mismatched commit_sha)
- `tests/fixtures/answers_*.json` (scripted answer sequences)

**CI:**

- pytest matrix on Python 3.11, 3.12, 3.13
- `ruff check` + `ruff format --check`
- `mypy src/examen` (strict)
- jsonschema regression: every fixture validated against `schema.json` each build

---

## Out of scope (v1) — explicit

- **`predict_output` question type** — schema reserves the type; generator does
  not emit; v2 lands it with a real sandbox (subprocess + timeout + restricted env)
- **Multi-user / team mode** — v1 is single-user, single-machine
- **Cross-repo dashboard UI** — queries exist, no UI surface
- **Git rename detection in topic stability** — file renames break Jaccard match
  and create new topic IDs; accepted for v1
- **Adversarial cheat detection** — out of scope by design
- **Sandbox for code execution** — deferred with `predict_output`
- **Non-Python language support for the runner** — runner is Python-only; quizzes
  *about* any language code-review-graph supports (24+) work fine

---

## Future work (v2+)

- **Sandbox for `predict_output`** — subprocess-based pure-function executor;
  unlocks the third question type
- **Cross-repo dashboard** — web UI surfacing the cross-repo SQL queries
- **Team mode** — multi-user with shared topic history; "team weak spots"
- **Calibration personalization** — per-user prior; account for systematic
  over- or under-confidence in the scoring rule
- **Git-aware topic stability** — use rename detection to preserve topic IDs
  across refactors
- **CI integration** — `examen ci` produces a non-interactive summary suitable
  for blocking merges (gating mode, opt-in)

---

## Glossary

- **Brier score** — proper scoring rule for probabilistic forecasts; in our
  context, `1 - (correctness - confidence)²`, rewards calibrated confidence
- **Leiden community** — algorithm for detecting cohesive clusters in a graph;
  used here on the call graph to discover code "topics" structurally
- **Jaccard similarity** — `|A ∩ B| / |A ∪ B|` for sets; used here to match
  topics across sessions when community IDs are unstable
- **Topic stability** — preserving topic identity across sessions so trends are
  plotable; v1 uses Jaccard ≥ 0.6 on file sets
- **Drill** — adaptive sub-sequence triggered by a miss; probes deeper in the
  same topic to find the floor
- **Floor (of understanding)** — lowest difficulty at which the user still
  answers correctly in a topic; the diagnostic, not the score
- **Miscalibration** — signed gap between confidence and correctness; positive
  means overconfident, negative means underconfident

---

## Open questions for implementation phase

These were decided in brainstorming but warrant verification during the implementation
plan and the first usable build:

- **Jaccard threshold** of 0.6 for topic stability is a tunable guess.
- **Default question budget** of 10 may feel short for `repo` mode; consider
  per-mode defaults (10 for diff, 15 for path, 20 for repo).
- **Drill budget** of 2 may be too aggressive on the side of brevity; observe
  in real use.
- **htmx vendoring vs CDN** — vendoring is more honest about the "no network"
  story for the runner; CDN is smaller install. Lean vendor.

---
