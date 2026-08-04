# Changelog

## [0.3.1] — 2026-08-04

### Fixed
- Accuracy, calibration quality, and confidence bias are now stored and shown
  as separate measures; grades, trends, heatmaps, and weak-topic ranking use
  raw weighted correctness.
- In-flight sessions persist an immutable artifact snapshot, ordered answers,
  selected choices, and current-question timing, so restart recovery is
  deterministic and historical review content cannot drift.
- Concurrent submits, cross-process recovery, first-open migrations, and prune
  operations are serialized and atomic instead of risking stale progress or
  partially deleted history.
- Artifact validation now rejects duplicate topics/questions, invalid drill
  placement, non-finite or out-of-range weights, and empty, duplicate, or
  impossible blast-radius answer sets.
- Retention review shows the user's saved selection and keeps partial Jaccard
  answers visible with their missed and extra files.

### Changed
- The bundled generator defaults to Jaccard blast-radius grading, uses aligned
  10-question diff/path and 15-question repo budgets, and ships enough drills
  for every example topic.
- Release builds run the complete type, lint, test, mirror, distribution, and
  clean-install checks before Trusted Publishing.

## [0.3.0] — 2026-07-01

First public release. `pip install examen` now works.

### Added
- Retention review on the results screen: an inline, expandable section that
  turns each answered question worth revisiting into a correction card,
  ordered most-malleable-memory first (sure-but-wrong, then wrong, then lucky
  guesses; what you already knew is omitted). It closes with a spaced re-quiz
  plan that reuses `examen revise`. Native `<details>`/`<summary>`, no
  JavaScript.
- Importance-weighted scoring: a question's `weight` now shifts the overall
  and per-topic score and calibration, so a wrong answer on a high-importance
  question costs more than one on a peripheral util.
- Published on PyPI via GitHub Actions Trusted Publishing (OIDC, no stored
  token). New releases are cut by tagging a version and creating a GitHub
  Release.
- `CONTRIBUTING.md` documenting the `main` / `release/*` / `feat/*` branch
  model.

### Changed
- Stricter artifact schema: the question-type enum is `mc` and `blast_radius`
  only (`predict_output` is now rejected, not merely reserved, until a safe
  execution sandbox exists), and multiple-choice questions must carry exactly
  four options with ids `a`, `b`, `c`, and `d`.
- The generator skill is realigned with `code-review-graph` 2.3.x and selects
  quiz targets importance-first (critical flows, high blast-radius, under-tested
  code) instead of by raw node degree.
- Package metadata is PyPI-complete: trove classifiers, keywords, and project
  URLs.

## [0.2.0] — 2026-06-25

### Added
- `examen validate <artifact>`: check an artifact against the schema,
  version, and topic cross-references without serving it. Catches bad
  generator output before you sit down to a quiz.
- `examen revise --repo PATH`: surface a repo's weakest topics from history
  and print a ready-to-paste Claude Code command to re-quiz them. The
  results screen shows the same call to action. Closes the retention loop;
  the runner stays LLM-free.
- Shareable results card (`/session/{id}/card`, linked from the results
  screen): a self-contained, screenshot-ready HTML card with a letter grade
  and per-topic bars. File paths are stripped — it never leaks repo
  structure.
- Friendly "session expired" page for any lost/stale/restarted session,
  served with 200 so the htmx swap still happens.

### Changed
- Runner UI rewritten: light + dark themes, labeled confidence chips,
  fade-through stage transitions, bead-row progress, two-channel heatmap.
- Confidence is now rated alongside the answer on a single screen (was a
  two-stage confidence-then-answer flow).
- Code context is loaded from the repo and rendered with light Python
  syntax highlighting.
- Keyboard: 1-5 selects a confidence chip, Enter submits.
- Type checking migrated from mypy to ty.

### Fixed
- `examen skill install` works from a PyPI wheel — the skill bundle is now
  packaged (it was previously absent, so install failed for pip users).
- `examen --version` reads from package metadata (was a hardcoded `0.1.0`
  that had drifted from the real version).
- `make dist` builds cleanly: portable interpreter, the build venv is
  gitignored out of the sdist, and the duplicate wheel force-include is
  gone.
- Per-topic results verdict no longer reads the calibration sign backwards.
- Stale or forged question/results links degrade to the expired page
  instead of returning 4xx/5xx.
- `examen serve` gained `--host` (default `127.0.0.1`). The hosted-demo
  Dockerfile passed `--host 0.0.0.0`, which the CLI did not accept and the
  server hard-bound to localhost — so the container would have crashed on
  startup or been unreachable behind the Fly proxy. The demo can now bind a
  container-reachable address.

### Internal
- `serve.py` reduced to routing; logic split into `codeview`, `viewmodel`,
  and `sessions` modules. Artifact is statically typed (TypedDict mirror of
  `schema.json`); all SQL lives in the store layer; the live-session
  registry is bounded. 160 tests; ty and ruff clean.

### Removed
- Dead `code-review-graph` runtime dependency and the speculative codegraph
  client / artifact drift-check verifier (see
  `docs/codegraph-schema-notes.md`).

## [0.1.0] — 2026-05-17

Initial release.

### Added
- Quiz artifact JSON Schema v1 (MC + blast-radius question types).
- Runner: FastAPI + htmx browser UI, confidence-locked Brier scoring,
  two-channel heatmap, longitudinal SQLite store with topic stability via
  Jaccard matching.
- CLI: `examen serve`, `history`, `trend`, `prune`, `skill install`.
- Claude Code skill: `generate-diff`, `generate-path`, `generate-repo`
  modes, grounded in `code-review-graph` MCP tools.
- Codegraph-backed answer key verification with drift detection.

### Not yet
- `predict_output` question type (requires sandbox; v2).
- Cross-repo dashboard UI.
- Team / multi-user mode.
- Real `code-review-graph` schema reconciliation (currently uses defensive
  fallback; see `docs/codegraph-schema-notes.md`).
