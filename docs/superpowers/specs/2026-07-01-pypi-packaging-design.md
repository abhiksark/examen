# Examen — PyPI-ready packaging and TestPyPI dry-run

## Context

Examen is packaged with hatchling and its `pyproject.toml` already carries the
essentials: `name = "examen"`, `version = "0.3.0"`, `description`, `readme`,
`license = { file = "LICENSE" }`, `requires-python = ">=3.11"`, `authors`,
runtime dependencies, a `dev` extra, and the `examen` console script. The wheel
config force-includes the Claude Code skill bundle (`skill/examen` → the
installed `examen/_skill`) and ships the in-package data files (HTML templates,
CSS/JS static assets, `artifact/schema.json`, `store/migrations/v1_initial.sql`,
and the `py.typed` marker).

Verified state at design time:

- The name `examen` is unregistered on both PyPI and TestPyPI (both return
  HTTP 404). A name-similarity block can still surface at upload time.
- There is no git remote and no `.github/workflows/`, so Trusted Publishing
  (GitHub OIDC) cannot be wired yet; a first upload is token-based.
- `build` and `twine` are not installed.
- Missing PyPI metadata: `classifiers`, `keywords`, `[project.urls]`.

## Goal

Make the package fully PyPI-ready and prove the entire publish pipeline against
TestPyPI, without spending the one-shot real `0.3.0` release before launch.
PyPI rejects re-uploads of an existing version, so a premature real publish
would commit the launch prematurely.

## Scope

Prepare, verify, and dry-run only. The real PyPI publish and the
trusted-publishing CI are explicitly deferred to launch (see Non-goals).

## Design

### 1. Metadata additions (`pyproject.toml`)

Add to `[project]`:

- `keywords = ["quiz", "comprehension", "code-review", "codebase",
  "local-first", "fastapi", "developer-tools"]`
- `classifiers`:
  - `Development Status :: 4 - Beta`
  - `Intended Audience :: Developers`
  - `License :: OSI Approved :: MIT License`
  - `Programming Language :: Python :: 3.11`
  - `Programming Language :: Python :: 3.12`
  - `Programming Language :: Python :: 3.13`
  - `Framework :: FastAPI`
  - `Topic :: Software Development :: Quality Assurance`
  - `Topic :: Education :: Testing`
  - `Operating System :: OS Independent`
  - `Environment :: Web Environment`

Add a new `[project.urls]` table:

- `Homepage = "https://github.com/abhiksark/examen"`
- `Repository = "https://github.com/abhiksark/examen"`
- `Issues = "https://github.com/abhiksark/examen/issues"`
- `Changelog = "https://github.com/abhiksark/examen/blob/main/CHANGELOG.md"`

Keep `license = { file = "LICENSE" }` unchanged. The PEP 639 SPDX form
(`license = "MIT"` + `license-files`) is not adopted here to avoid a build-tool
version risk for no functional gain.

### 2. Build and verify locally (no network)

- Install `build` and `twine` into `.venv`.
- Run `python -m build` to produce the sdist and wheel in `dist/`.
- Run `twine check dist/*` to validate metadata and confirm the README renders
  on PyPI.
- Inspect the built wheel and confirm the non-Python payload is present under
  `examen/`: `templates/*.html`, `static/` (CSS and JS), `artifact/schema.json`,
  `store/migrations/v1_initial.sql`, `py.typed`, and the force-included
  `_skill/` bundle. `twine check` does not verify file inclusion, and this
  package depends on those data files at runtime.
- Install the built wheel into a throwaway venv and confirm `examen --version`
  reports `0.3.0`, `examen --help` runs, and `examen skill install` locates the
  bundled `_skill`.

### 3. TestPyPI dry-run (network; upload is the maintainer's interactive step)

- The maintainer creates a TestPyPI API token.
- The plan prepares the exact `twine upload --repository testpypi dist/*`
  command; the maintainer runs it via a `!` shell line so the token is never
  written into the session transcript.
- Verify the real install path from TestPyPI in a fresh venv:
  `pip install -i https://test.pypi.org/simple/
  --extra-index-url https://pypi.org/simple/ examen`
  (the extra index is required because runtime dependencies such as fastapi are
  not mirrored on TestPyPI), then confirm `examen --version` and
  `examen skill install`.

## Non-goals

- No real PyPI publish of `0.3.0`. That happens at launch.
- No trusted-publishing GitHub Actions workflow. That waits until the GitHub
  remote exists.
- No PEP 639 SPDX license migration.
- No git remote creation or push. That is a separate launch-ops step.

## Verification

- `twine check dist/*` passes for both artifacts.
- The wheel contains `examen/templates/`, `examen/static/`,
  `examen/artifact/schema.json`, `examen/store/migrations/v1_initial.sql`,
  `examen/py.typed`, and `examen/_skill/`.
- A from-TestPyPI install in a clean venv runs `examen --version` (`0.3.0`) and
  `examen skill install`.
- The full test suite, `ruff check .`, and `ty check` remain clean after the
  metadata edit.

## Open decision deferred elsewhere

- Launch date / go-no-go, which gates the real publish and the CI workflow.

## Outcome (2026-07-01, scope changed by maintainer decision)

During execution the maintainer chose to publish directly to real PyPI via
GitHub Actions Trusted Publishing (OIDC, no token) rather than run a TestPyPI
dry-run. This supersedes the "dry-run only" scope and the "no
trusted-publishing workflow" / "no git remote" non-goals above. The local
verification (twine check, wheel-payload assertion, clean-venv install) still
ran first and de-risked the artifacts.

- Public repo created: https://github.com/abhiksark/examen
- Trusted publisher: repo `abhiksark/examen`, workflow
  `.github/workflows/publish.yml`, environment `pypi`.
- Published: https://pypi.org/project/examen/0.3.0/ — `pip install examen`
  verified in a clean venv (`examen, version 0.3.0`, `_skill` bundled).
- Still deferred: a `0.3.0` CHANGELOG entry and optional GitHub `pypi`
  environment review gate for future releases.
