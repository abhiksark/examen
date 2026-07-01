# Contributing to Examen

Thank you for your interest in improving Examen.

## Branching

Examen uses three kinds of branch:

- `main` is the always-releasable trunk and the default branch. It stays green at every commit, and pull requests are opened against it.
- `release/vX.Y` is a short-lived stabilization branch for one minor release line. It is cut from `main` when a release is being prepared, it receives only stabilization fixes, and the `vX.Y.Z` tag is created on it. Fixes made on it are merged back into `main`.
- `feat/<slug>` is a short-lived feature branch. It is cut from `main`, and it is merged back into `main` once the work is complete and the test suite passes.

Keep feature branches focused and short-lived. Update your branch from `main` before opening a pull request.

## Before you open a pull request

Run each of these from the repository root and confirm all are clean:

- `make test` runs the full pytest suite.
- `make typecheck` runs the type checker.
- `ruff check .` runs the linter.
