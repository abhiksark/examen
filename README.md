# Examen

**Self-administered comprehension quiz for AI-assisted code.**

When Claude / Cursor / Copilot writes code at the speed of your typing, your
understanding lags behind your shipping velocity. Two weeks later, in a code
review or an incident, you discover you can't actually explain what got
merged. Examen quizzes you on the code you (and your AI) just wrote, with a
**forced confidence rating** before each answer, so the output isn't just "you
got 7/10" — it's *"you are confidently wrong about billing."*

Status: **v0.1.0**, single-user, runs locally, no telemetry, no network calls
outside `localhost`. Not on PyPI yet — install from source.

---

## Table of contents

- [Try it in 60 seconds (no Claude Code needed)](#try-it-in-60-seconds-no-claude-code-needed)
- [Full setup with Claude Code](#full-setup-with-claude-code)
- [How it works](#how-it-works)
- [CLI reference](#cli-reference)
- [File locations](#file-locations)
- [Known limitations (v0.1.0)](#known-limitations-v010)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [Design docs](#design-docs)
- [License](#license)

---

## Try it in 60 seconds (no Claude Code needed)

The repo ships a hand-crafted test fixture. You can take a real 5-question
quiz against it without involving Claude or `code-review-graph` at all — good
for seeing the UX before committing to the full setup.

```bash
git clone <this-repo> examen && cd examen
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .

examen serve tests/fixtures/example_quiz_small.json
```

Your browser opens at `http://127.0.0.1:8780/start`. Click *Start quiz*, work
through the 5 questions (each one asks for confidence 1–5 **before** showing
the answer options), and end at a results screen with a topic heatmap and a
calibration score.

The fixture covers fictional auth/billing/api modules — the questions are
toys, but the flow is exactly what real generated quizzes look like.

---

## Full setup with Claude Code

The end-to-end use case is: *generate a quiz from the diff I just merged,
take it, see what I don't actually understand.*

### Prerequisites

- Python **3.11 or newer**
- [Claude Code](https://claude.com/claude-code) installed and working
- [`code-review-graph`](https://github.com/tirth8205/code-review-graph) for
  indexing the target repo's call graph

### One-time install

```bash
# 1. Install Examen from source (not on PyPI yet).
git clone <this-repo> examen && cd examen
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e .

# 2. Drop the Claude Code skill into ~/.claude/skills/examen.
examen skill install

# 3. Install code-review-graph (see its repo for current install command).
pip install code-review-graph
```

### Per-repo setup

In the repo you want to be quizzed on:

```bash
cd /path/to/your-project
code-review-graph build         # indexes the repo; one-time per repo
```

This creates `.code-review-graph/` (gitignored by Examen's gitignore template,
but if you're adding to an existing project add it yourself).

### Generate and take a quiz

Inside that project, open Claude Code and type one of:

```
/examen:generate-diff                            # quiz on git diff vs main
/examen:generate-path src/auth                   # quiz on a directory
/examen:generate-repo                            # quiz on the whole repo
```

The skill writes a quiz artifact to `.examen/quizzes/quiz-<uuid>.json` in
the repo root and prints:

```
Ready. Run: examen serve .examen/quizzes/quiz-<uuid>.json
```

Run that command (from any shell, doesn't need to be Claude Code), and the
browser opens at `http://127.0.0.1:8780/start`.

---

## How it works

Two halves, one JSON contract between them.

```
┌─────────────────────────────────────────────────────────────────┐
│  Generator  (Claude Code skill: examen)                         │
│  - Reads code through code-review-graph MCP tools                │
│  - Claude authors questions grounded in graph facts              │
│  - Emits quiz-<uuid>.json (the artifact)                         │
└──────────────────────────┬──────────────────────────────────────┘
                           │ JSON file on disk
                           ▼
┌─────────────────────────────────────────────────────────────────┐
│  Runner     (Python, FastAPI + htmx + SQLite)                   │
│  - `examen serve <quiz.json>` opens browser at localhost         │
│  - Confidence committed BEFORE answer is revealed (server-locked)│
│  - Brier-style scoring: confident-and-wrong → 0.0, uncertain-    │
│    and-wrong → 1.0 (perfectly calibrated honesty)                │
│  - Two-channel heatmap: correctness × miscalibration            │
│  - Longitudinal history in ~/.examen/history.db                  │
│                                                                  │
│  HARD RULE: runner never calls an LLM, never makes network       │
│  requests beyond serving on 127.0.0.1.                           │
└─────────────────────────────────────────────────────────────────┘
```

The **artifact format is the contract.** Anyone could write a different
generator (different model, manual authoring, custom static analysis) and the
runner doesn't change.

### Why confidence-before-answer matters

A multiple-choice question with 4 options gives you a 25% chance of guessing
right. Without measuring confidence, "I got it right" doesn't distinguish
between *knowing* and *guessing*. With confidence locked before reveal:

| Confidence | Correctness | Brier score | Interpretation |
|---|---|---|---|
| 5 (sure) | 1.0 | **1.00** | You knew it. |
| 5 (sure) | 0.0 | **0.00** | You were confidently wrong — the dangerous case. |
| 1 (no idea) | 0.0 | **1.00** | You said you didn't know, and you didn't. Calibrated. |
| 1 (no idea) | 1.0 | 0.44 | Got lucky — partial credit only. |
| 3 (medium) | 1.0 | 0.75 | Right with reasonable uncertainty. |

The "confidently wrong" cell is what the tool is hunting. The heatmap surfaces
**miscalibration** separately from **score** so a topic where you scored 0.6
but were wildly overconfident gets flagged with a ⚠.

---

## CLI reference

```
examen serve <artifact> [--port N] [--history-db PATH] [--no-browser]
```
Open the quiz UI in a browser for a given artifact. Default port `8780`;
picks the next free port if taken. `--no-browser` is useful for SSH/headless.

```
examen history [--repo PATH]
```
List past sessions across all repos (5 most recent per repo), or filtered to
one repo's full history with `--repo /path/to/repo`.

```
examen trend --repo PATH [--topic LABEL]
```
ASCII bar chart of overall score over time for one repo; pass `--topic` to
plot just that topic's trend ("am I getting better at auth?").

```
examen prune --older-than 30d|6w|6mo|1y [--yes]
```
Delete completed sessions older than the given duration. Cascades through
answers and topic-snapshots. Confirms unless `--yes`.

```
examen skill install [--dest PATH]
```
Copy the Claude Code skill bundle to `~/.claude/skills/examen` (or `--dest`).
Asks before overwriting an existing install.

```
examen generate
```
Stub. Quiz generation lives in the Claude Code skill, not the CLI. Prints a
pointer and exits with code 2.

```
examen --version
examen --help
```

---

## File locations

| Path | What |
|---|---|
| `~/.examen/history.db` | Longitudinal SQLite store: every session, answer, topic snapshot. ~5 KB per session. |
| `<repo>/.examen/quizzes/quiz-<uuid>.json` | Quiz artifacts the skill writes. Gitignored. |
| `<repo>/.code-review-graph/` | `code-review-graph` index. Gitignored (it's regeneratable). |
| `~/.claude/skills/examen/` | Where `examen skill install` drops the skill bundle. |

Nothing leaves your machine. The runner only binds `127.0.0.1`.

---

## Known limitations (v0.1.0)

Be honest with yourself before relying on this:

- **Blast-radius drift detection is currently a false-positive machine.** The
  runner queries `code-review-graph`'s SQLite for a `get_impact_radius` check;
  the real schema doesn't have the table our query expects yet (see
  `docs/codegraph-schema-notes.md`). The verifier currently returns "drift
  detected" for every blast-radius question. The runner serves the baked
  answer anyway — quizzes still work — but the "your code has changed since
  this quiz was generated" warning is unreliable. Reconciliation is on the
  v0.2.0 list.
- **`predict_output` question type is not implemented.** Schema reserves it,
  generator doesn't emit it. Lands in v0.2.0 alongside a real sandbox.
- **Single-user, single-machine.** No multi-user, no team mode, no
  shared-history. The history db is local.
- **No git rename detection.** If you rename `auth/` to `authentication/`,
  every topic in that area gets a new ID and trend continuity breaks.
- **Cheat-resistant only by social contract.** Copying a question into another
  LLM defeats the tool. It's a self-honesty instrument, not an adversarial
  assessment.
- **Session state is in-memory.** A runner restart mid-session loses the
  in-flight question (DB has the answers committed so far, but the adaptive
  state machine resets). Resume support is partial.

---

## Development

```bash
git clone <this-repo> examen && cd examen
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Run the test suite (97 tests, ~0.3s)
pytest

# Type checking
mypy src/examen

# Lint
ruff check .

# Sync skill schema copy + example fixture (after editing source schema)
make sync-schema
make sync-example
```

Project layout:

```
src/examen/
├── adaptive/      # scoring + state machine
├── artifact/      # JSON schema, loader, verifier
├── codegraph/     # read-only wrapper around code-review-graph
├── store/         # SQLite store (migrations, repos, sessions, topics)
├── static/        # vendored htmx + CSS
├── templates/     # Jinja2 templates for the 4 screens
├── cli.py         # Click CLI
└── serve.py       # FastAPI app

skill/examen/      # Claude Code skill bundle (markdown prompts)
tests/             # unit, integration, smoke tests
docs/              # design spec, implementation plan, codegraph notes
```

Conventions: every Python file starts with a `# path/to/file.py` comment;
strict mypy; Google Python Style; no Claude attribution in commits.

---

## Troubleshooting

**"Module 'examen.cli' has no attribute 'main'" after `pip install -e .`**
Re-run `pip install -e ".[dev]"` after switching branches — entry points are
re-registered at install time.

**`examen --version` says command not found**
The console script is registered via `pyproject.toml`'s `[project.scripts]`.
Make sure the venv is activated, or call directly: `.venv/bin/examen --version`.

**`/examen:generate-*` doesn't appear in Claude Code**
Verify the skill is installed: `ls ~/.claude/skills/examen/SKILL.md`. If
missing, run `examen skill install`. Restart Claude Code to pick up new
skills.

**The skill complains that `code-review-graph` isn't built**
Run `code-review-graph build` from your repo root. Indexing 1000+ files
takes a couple of minutes the first time.

**Quiz artifact fails to load: "Artifact fails schema validation"**
The skill version that wrote the artifact may be out of sync with the runner
version. Regenerate the quiz with the current skill, or downgrade the runner
to match.

**"Port 8780 taken"**
Examen picks the next free port and prints the new URL on stderr. Or pass
`--port N` explicitly.

**The browser doesn't open automatically**
Use `--no-browser` and copy the URL yourself. Examen prints it before
launching uvicorn so you can see it regardless.

---

## Design docs

The full design is in `docs/superpowers/specs/2026-05-17-examen-design.md`
(~800 lines). The phased implementation plan is in
`docs/superpowers/plans/2026-05-17-examen-implementation.md` (~5000 lines).
Codegraph integration notes: `docs/codegraph-schema-notes.md`.

---

## License

MIT. See `LICENSE`.
