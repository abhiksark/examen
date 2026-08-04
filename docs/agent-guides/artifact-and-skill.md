# Artifact and Skill Contracts

The JSON artifact is the contract between the Claude Code generator and the local Python runner.
Treat changes to either side as cross-component changes.

## Sources and mirrors

- `src/examen/artifact/schema.json` is the source schema.
- `skill/examen/artifact-schema.json` is the bundled mirror. Run `make sync-schema` after an
  intentional source-schema change.
- `tests/fixtures/example_quiz_small.json` is the source example fixture.
- `skill/examen/examples/example_quiz.json` is the bundled mirror. Run `make sync-example`
  after an intentional fixture change.
- `make check` runs both synchronization steps before type checking, Ruff, and tests, so inspect
  the diff afterward.

## Validation and scoring

- Keep schema validation and `src/examen/artifact/loader.py` semantic validation aligned.
  Cross-reference, uniqueness, and answer-shape rules that JSON Schema cannot express belong in
  the loader and need focused negative tests.
- Supported question types are `mc` and `blast_radius`; do not reintroduce `predict_output`
  without a safe, deterministic grading design.
- Multiple-choice questions have exactly four options with stable option identifiers.
- Question identifiers remain unique across baseline and drill pools. Topic references and
  blast-radius answer sets must resolve to declared data.
- Blast-radius grading supports `jaccard` and `exact`. Generator-authored questions use
  `jaccard` by default so partially correct sets receive partial credit; use `exact` only when an
  intentionally all-or-nothing answer is required. Raw correctness and Brier-style per-answer
  calibration scores both remain normalized in `0..1`; aggregate and present them as separate
  accuracy and calibration-quality values. Question importance weights affect session/topic
  aggregates only and must remain finite in the schema's `0 < weight <= 2.5` range.
- Preserve current-question submission enforcement and duplicate-submit idempotency when
  changing adaptive or web flows. Smoke tests should submit to the action rendered by the current
  page because drill questions can alter the sequence.

## Generator changes

- Keep `skill/examen/SKILL.md`, its mode-specific prompts, the shared authoring prompt, and the
  artifact contract consistent.
- Keep question-budget defaults explicit and aligned across the shared skill and mode prompts:
  diff and path modes default to a total runner budget of 10 questions, while repo mode defaults
  to 15. The baseline pool sets that cap; pre-baked drills can replace remaining baseline slots
  after a miss, but do not extend the session beyond the configured budget.
- Validate graph-derived claims with the documented code-review-graph tools. Do not label an
  LLM-projected answer as codegraph-grounded.
- Generated quizzes belong under `.examen/quizzes/` in the target repository and must not be
  committed here.

For contract work, run at least:

```bash
make check
git diff --check
```

Also inspect both synchronized pairs directly and include loader, scoring, adaptive-loop, and
submit-flow tests appropriate to the changed behavior.
