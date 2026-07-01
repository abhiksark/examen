# Repository Guidelines

## Project Structure & Module Organization

Examen is a Python 3.11 package under `src/examen`. Core runner code lives in `cli.py`, `serve.py`, `sessions.py`, and `viewmodel.py`; domain modules are split into `adaptive/`, `artifact/`, and `store/`. Jinja templates and browser assets live in `src/examen/templates/` and `src/examen/static/`. The Claude Code skill bundle is in `skill/examen/`, design notes are in `docs/`, launch materials are in `assets/launch/`, and tests are split between `tests/unit/` and `tests/smoke/` with fixtures in `tests/fixtures/`.

## Build, Test, and Development Commands

Set up locally with `python3.11 -m venv .venv`, `source .venv/bin/activate`, then `pip install -e ".[dev]"`. Use `pytest` or `make test` for the test suite. Run `ty check` or `make typecheck` for type checking, and `ruff check .` for linting. `make check` syncs the skill schema and example fixture, then runs type checking and tests. `make dist` builds and validates wheel/sdist artifacts in `dist/`. For manual UI checks, run `examen serve tests/fixtures/example_quiz_small.json`.

## Coding Style & Naming Conventions

Use Python 3.11 features and keep lines within Ruff's 100-character limit. Follow Google Python Style, `snake_case` for modules, functions, and variables, and descriptive test names such as `test_submit_idempotent.py`. Existing Python files begin with a `# path/to/file.py` comment; keep that convention for new files. Run `ruff check .` before submitting style-sensitive changes.

## Testing Guidelines

Tests use pytest with `test_*.py` discovery from `pyproject.toml`. Put focused logic tests in `tests/unit/` and FastAPI/CLI flow checks in `tests/smoke/`. When changing artifact schema or the bundled skill example, run `make sync-schema` and `make sync-example`, or use `make check`. Prefer targeted runs while developing, for example `pytest tests/unit/test_artifact_loader.py`, then run the full suite before a PR.

## Commit & Pull Request Guidelines

Recent history uses Conventional Commit-style subjects such as `feat(card): ...`, `fix(deploy): ...`, and `docs(changelog): ...`; keep subjects imperative and scoped when useful. Do not add Claude attribution to commits. PRs should describe the behavior change, mention tests run, link related issues, and include screenshots or result-card examples for UI changes.

## Security & Configuration Tips

The runner is local-first and binds to `127.0.0.1` by default. Do not commit generated quiz artifacts, `.code-review-graph/`, local history databases, virtualenvs, or build outputs.
