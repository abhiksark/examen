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
- `make check` runs both synchronization steps before type checking and tests, so inspect the
  diff afterward.

## Validation and scoring

- Keep schema validation and `src/examen/artifact/loader.py` semantic validation aligned.
  Cross-reference, uniqueness, and answer-shape rules that JSON Schema cannot express belong in
  the loader and need focused negative tests.
- Supported question types are `mc` and `blast_radius`; do not reintroduce `predict_output`
  without a safe, deterministic grading design.
- Multiple-choice questions have exactly four options with stable option identifiers.
- Question identifiers remain unique across baseline and drill pools. Topic references and
  blast-radius answer sets must resolve to declared data.
- Blast-radius grading is exact. Stored per-answer scores remain normalized in `0..1`; question
  importance weights affect session/topic aggregation only.
- Preserve current-question submission enforcement and duplicate-submit idempotency when
  changing adaptive or web flows. Smoke tests should submit to the action rendered by the current
  page because drill questions can alter the sequence.

## Generator changes

- Keep `skill/examen/SKILL.md`, its mode-specific prompts, the shared authoring prompt, and the
  artifact contract consistent.
- Validate graph-derived claims with the documented code-review-graph tools. Do not label an
  LLM-projected answer as codegraph-grounded.
- Generated quizzes belong under `.examen/quizzes/` in the target repository and must not be
  committed here.

For contract work, run at least:

```bash
make check
.venv/bin/ruff check .
git diff --check
```

Also inspect both synchronized pairs directly and include loader, scoring, adaptive-loop, and
submit-flow tests appropriate to the changed behavior.
