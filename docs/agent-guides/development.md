# Development Rules

## Architecture

- `src/examen/cli.py` owns the Click command surface. Keep command orchestration thin and
  put reusable behavior in the relevant domain module (`paths.py`, `doctor.py`,
  `gitmeta.py`, `quiz_flow.py` when present).
- `src/examen/serve.py` composes the FastAPI runner. Deterministic transitions and replay belong
  in `runtime.py` and `recovery.py`; grading and persisted aggregates belong in `results.py`;
  live cache state belongs in `sessions.py`; presentation shaping belongs in `viewmodel.py`.
- `src/examen/artifact/` is the untrusted JSON boundary. Validate before constructing runtime
  state; semantic rules that JSON Schema cannot express belong in the loader.
- `src/examen/adaptive/` owns question sequencing and scoring. Preserve the separation between
  raw correctness, normalized calibration-quality scores, and their importance-weighted
  aggregates.
- `src/examen/store/` owns SQLite persistence. Evolve stored data through explicit migrations,
  keep session artifact snapshots immutable, and preserve enough ordered state to replay an
  unfinished adaptive session safely after restart.
- Templates under `src/examen/templates/` and assets under `src/examen/static/` form one UI.
  Keep server-rendered state, HTMX behavior, keyboard behavior, and view models consistent.

## Runtime boundaries

- The runner is local-first and must not call an LLM, send telemetry, or make outbound network
  requests. Quiz generation is the separate responsibility of `skill/examen/`.
- Default serving stays on `127.0.0.1`. Hosted-demo behavior must be explicit through CLI and
  environment options and must not weaken local defaults.
- Persistent history defaults to `~/.examen/history.db`; tests and hosted demos should use a
  temporary database or ephemeral mode rather than user history.
- Never commit generated `.examen/` quizzes, local databases, `.code-review-graph/`, virtual
  environments, or build output.

## Editing

- Read the current implementation and its tests before changing behavior. Current code,
  configuration, and tests take precedence over historical plans.
- Use Python 3.11+ features, Google Python Style, descriptive `snake_case` names, and Ruff's
  100-character line limit.
- Every new non-empty Python file starts with a repository-relative path comment such as
  `# src/examen/example.py`.
- Keep functions and modules focused. Prefer explicit state and names over speculative
  abstractions.
- Put focused domain tests in `tests/unit/` and CLI/FastAPI behavior tests in `tests/smoke/`.
- For visual changes, update render/flow tests and inspect the affected screens in a browser.
  Include screenshots or result-card examples in the pull request when they aid review.
