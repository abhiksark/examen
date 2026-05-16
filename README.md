# Examen

Self-administered comprehension quiz for AI-assisted code.

The shipping velocity of AI-assisted development outruns understanding. Examen
quizzes you on the code you (and your AI) just wrote, with confidence-locked
scoring that surfaces what you actually know versus what you think you know.

## How it works

Two halves connected by a JSON artifact:

1. **Generator** — a Claude Code skill (`/examen:generate-diff`, `-path`, `-repo`)
   reads your code through [`code-review-graph`](https://github.com/tirth8205/code-review-graph),
   authors questions grounded in graph facts, and emits a quiz artifact.
2. **Runner** — `examen serve <quiz.json>` opens a browser, asks each question
   with a confidence rating committed *before* the answer is revealed, and
   produces a two-channel heatmap of correctness × calibration.

## Install

```bash
pip install examen                      # runner
examen skill install                    # copies skill to ~/.claude/skills/examen
code-review-graph install               # codegraph (see its docs)
```

## Use

In Claude Code, generate a quiz:

```
/examen:generate-diff
```

This writes `.examen/quizzes/quiz-<uuid>.json` in your repo. Then in your
terminal:

```bash
examen serve .examen/quizzes/quiz-<uuid>.json
```

A browser opens at `http://127.0.0.1:8780/start`.

## CLI

```
examen serve <artifact>          # run the quiz UI
examen history [--repo PATH]     # list past sessions
examen trend --repo PATH         # ASCII trend chart
examen prune --older-than 6mo    # cleanup
examen skill install             # install skill bundle into ~/.claude/skills
examen --version
```

## Design

See `docs/superpowers/specs/2026-05-17-examen-design.md`.

## License

MIT.
