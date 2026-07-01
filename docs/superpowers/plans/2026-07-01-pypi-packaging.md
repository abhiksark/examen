# PyPI Packaging and TestPyPI Dry-Run Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task (inline; the TestPyPI upload is the maintainer's interactive step). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make `examen` fully PyPI-ready (metadata + verified build) and prove the whole publish pipeline against TestPyPI, without spending the one-shot real `0.3.0` release.

**Architecture:** Add the missing PyPI metadata to `pyproject.toml` on a `feat/pypi-packaging` branch off `main`, build the sdist + wheel with `python -m build`, validate with `twine check`, assert the data-file payload actually ships in the wheel, smoke-test the built wheel in a clean venv, then upload to TestPyPI (maintainer-run, token via `~/.pypirc` so it never enters the transcript) and verify a from-TestPyPI install. Merge back to `main` when green.

**Tech Stack:** hatchling build backend, `build`, `twine`, Python 3.11+, git (local, no remote).

Source spec: `docs/superpowers/specs/2026-07-01-pypi-packaging-design.md` (committed `7fe9cd7`).

## Global Constraints

- **Dry-run scope only.** NO real PyPI publish of `0.3.0`. NO trusted-publishing CI workflow. NO git remote creation or push. NO PEP 639 SPDX license change. These are all deferred to launch.
- **Version is `0.3.0`** (already set in `pyproject.toml`); do not change it.
- **Package name `examen`**, verified free on PyPI and TestPyPI at design time.
- **Project URL slug: `github.com/abhiksark/examen`** (repo does not exist yet; the URLs are forward-looking metadata).
- **Commits:** no AI/assistant mention, no `Co-Authored-By` trailer, scoped `git add <paths>` only. Never `git add -A`/`.`.
- **Never commit build artifacts.** `dist/`, `build/`, `*.egg-info/`, `.venv-build/` are already git-ignored; never force-add them.
- **Secret hygiene:** the TestPyPI token lives only in `~/.pypirc`. Never pass it on a command line or echo it (the `!` shell output is captured in the transcript).
- **Keep green:** the full test suite, `ruff check .`, and `ty check` stay clean after the metadata edit.

## Starting State (verified 2026-07-01)

- On `main` at `7fe9cd7` (spec commit), clean tree.
- `pyproject.toml` has `name`/`version = "0.3.0"`/`description`/`readme`/`license = { file = "LICENSE" }`/`requires-python = ">=3.11"`/`authors`/deps/`dev` extra/`[project.scripts]` and the hatchling wheel config with the `skill/examen` → `examen/_skill` force-include. It is MISSING `keywords`, `classifiers`, and `[project.urls]`.
- All 11 target classifiers validated against PyPI's official list. `LICENSE`, `README.md`, `CHANGELOG.md`, `skill/examen/` all present.
- Real package data files: `src/examen/templates/*.html`, `src/examen/static/{examen.css,htmx.min.js,keyboard.js,theme-bootstrap.js}`, `src/examen/artifact/schema.json`, `src/examen/store/migrations/v1_initial.sql`, `src/examen/py.typed`.
- `build`/`twine` are not installed in `.venv`.

---

## Task 1: Branch and add PyPI metadata

**Files:**
- Create: `docs/superpowers/plans/2026-07-01-pypi-packaging.md` (this file; commit on `main`).
- Modify: `pyproject.toml` (add `keywords`, `classifiers`, `[project.urls]`).

- [ ] **Step 1: Commit this plan doc on `main`**

```bash
git add docs/superpowers/plans/2026-07-01-pypi-packaging.md
git commit -m "docs(plan): PyPI packaging and TestPyPI dry-run"
```

- [ ] **Step 2: Create and switch to the feature branch**

```bash
git switch -c feat/pypi-packaging main
```
Expected: `Switched to a new branch 'feat/pypi-packaging'`.

- [ ] **Step 3: Add `keywords` and `classifiers` to `[project]`**

In `pyproject.toml`, immediately after the `authors = [...]` line (line 12), insert:

```toml
keywords = ["quiz", "comprehension", "code-review", "codebase", "local-first", "fastapi", "developer-tools"]
classifiers = [
  "Development Status :: 4 - Beta",
  "Intended Audience :: Developers",
  "License :: OSI Approved :: MIT License",
  "Programming Language :: Python :: 3.11",
  "Programming Language :: Python :: 3.12",
  "Programming Language :: Python :: 3.13",
  "Framework :: FastAPI",
  "Topic :: Software Development :: Quality Assurance",
  "Topic :: Education :: Testing",
  "Operating System :: OS Independent",
  "Environment :: Web Environment",
]
```

- [ ] **Step 4: Add the `[project.urls]` table**

In `pyproject.toml`, immediately after the `[project.scripts]` block:

```toml
examen = "examen.cli:main"
```

insert a blank line and then:

```toml
[project.urls]
Homepage = "https://github.com/abhiksark/examen"
Repository = "https://github.com/abhiksark/examen"
Issues = "https://github.com/abhiksark/examen/issues"
Changelog = "https://github.com/abhiksark/examen/blob/main/CHANGELOG.md"
```

- [ ] **Step 5: Verify the file still parses and the metadata is readable**

```bash
.venv/bin/python -c "import tomllib; d=tomllib.load(open('pyproject.toml','rb')); p=d['project']; print('keywords:', len(p['keywords'])); print('classifiers:', len(p['classifiers'])); print('urls:', list(p['urls']))"
```
Expected: `keywords: 7`, `classifiers: 11`, `urls: ['Homepage', 'Repository', 'Issues', 'Changelog']`.

- [ ] **Step 6: Confirm the suite, linter, and type checker are still clean**

```bash
.venv/bin/pytest -q 2>&1 | tail -1 && .venv/bin/ruff check . && .venv/bin/ty check 2>&1 | tail -1
```
Expected: `198 passed ...`, `All checks passed!` (ruff), `All checks passed!` (ty).

- [ ] **Step 7: Commit the metadata change**

```bash
git add pyproject.toml
git commit -m "build: add PyPI classifiers, keywords, and project URLs"
```
Expected: one commit on `feat/pypi-packaging` touching only `pyproject.toml`.

**Rollback:** `git switch main && git branch -D feat/pypi-packaging` (the plan-doc commit stays on `main`).

---

## Task 2: Build and verify locally

**Deliverable:** a `dist/` with an sdist + wheel that pass `twine check`, provably contain the data-file payload, and install-and-run cleanly. No commit (artifacts are git-ignored).

- [ ] **Step 1: Install the build tooling into `.venv`**

```bash
.venv/bin/pip install -q build twine
```

- [ ] **Step 2: Clean any prior build output**

```bash
rm -rf dist
```

- [ ] **Step 3: Build the sdist and wheel**

```bash
.venv/bin/python -m build 2>&1 | tail -5
ls -1 dist
```
Expected: `dist/examen-0.3.0.tar.gz` and `dist/examen-0.3.0-py3-none-any.whl`.

- [ ] **Step 4: Validate metadata and README rendering**

```bash
.venv/bin/twine check dist/*
```
Expected: `Checking dist/examen-0.3.0-py3-none-any.whl: PASSED` and the same for the `.tar.gz`.

- [ ] **Step 5: Assert the data-file payload actually ships in the wheel**

```bash
whl=$(ls dist/*.whl)
for p in examen/templates/base.html examen/static/examen.css \
         examen/artifact/schema.json examen/store/migrations/v1_initial.sql \
         examen/py.typed examen/_skill/SKILL.md; do
  if .venv/bin/python -m zipfile -l "$whl" | grep -qF "$p"; then echo "OK      $p"; else echo "MISSING $p"; fi
done
```
Expected: `OK` for all six paths. Any `MISSING` is a packaging defect — stop and fix `[tool.hatch.build.targets.wheel]` before continuing.

- [ ] **Step 6: Smoke-test the built wheel in a clean venv**

```bash
tmp=$(mktemp -d)
python -m venv "$tmp/venv"
"$tmp/venv/bin/pip" install -q "$(ls dist/*.whl)"
echo -n "version: " && "$tmp/venv/bin/examen" --version
"$tmp/venv/bin/python" -c "import examen, pathlib; print('SKILL bundled:', (pathlib.Path(examen.__file__).parent/'_skill'/'SKILL.md').exists())"
rm -rf "$tmp"
```
Expected: `version: examen, version 0.3.0` and `SKILL bundled: True`.

- [ ] **Step 7: Confirm no build artifact leaked into git**

```bash
git status --porcelain
```
Expected: empty (dist/ is git-ignored).

---

## Task 3: TestPyPI dry-run (maintainer interactive)

**Deliverable:** `examen 0.3.0` uploaded to TestPyPI and proven installable from it. No commit. The upload is run by the maintainer so the token stays out of the transcript.

- [ ] **Step 1: Maintainer creates a TestPyPI token and `~/.pypirc`**

Create an API token at `https://test.pypi.org/manage/account/token/` (scope: entire account for a first upload). Then create or edit `~/.pypirc` with a `[testpypi]` section (this file holds the secret; it is never printed):

```ini
[testpypi]
  repository = https://test.pypi.org/legacy/
  username = __token__
  password = pypi-<the-testpypi-token>
```

- [ ] **Step 2: Maintainer uploads to TestPyPI**

Run this yourself in the prompt with a leading `!` (credentials come from `~/.pypirc`, not the command line):

```
!.venv/bin/twine upload --repository testpypi dist/*
```
Expected: `Uploading examen-0.3.0-py3-none-any.whl` and `... .tar.gz`, ending with the `https://test.pypi.org/project/examen/0.3.0/` URL. If TestPyPI reports the name is too similar to an existing project, stop and report — the name may need adjusting before the real publish.

- [ ] **Step 3: Verify a from-TestPyPI install in a clean venv**

```bash
tmp=$(mktemp -d)
python -m venv "$tmp/venv"
"$tmp/venv/bin/pip" install -q -i https://test.pypi.org/simple/ \
  --extra-index-url https://pypi.org/simple/ "examen==0.3.0"
echo -n "version: " && "$tmp/venv/bin/examen" --version
"$tmp/venv/bin/python" -c "import examen, pathlib; print('SKILL bundled:', (pathlib.Path(examen.__file__).parent/'_skill'/'SKILL.md').exists())"
rm -rf "$tmp"
```
Expected: `version: examen, version 0.3.0` and `SKILL bundled: True`. (The `--extra-index-url` is required because runtime deps such as fastapi are not on TestPyPI. If the install 404s immediately after upload, wait a few seconds for TestPyPI to index and retry.)

**Re-run note:** TestPyPI, like PyPI, rejects re-uploading an existing version. If a fix requires another dry-run, build with a throwaway local version (for example append `.dev1` in `pyproject.toml`) for the TestPyPI upload, then revert it before merging.

---

## Task 4: Merge to `main` and accept

**Refs:** fast-forward `main` to `feat/pypi-packaging`, then delete the branch. The metadata commit is the only code change on the branch, so the merge is a fast-forward (identical history).

- [ ] **Step 1: Fast-forward `main` and delete the feature branch**

```bash
git switch main
git merge --ff-only feat/pypi-packaging
git branch -d feat/pypi-packaging
```
Expected: `Fast-forward` updating `pyproject.toml`; `Deleted branch feat/pypi-packaging`.

- [ ] **Step 2: Final acceptance on `main`**

```bash
git log --oneline -3
.venv/bin/pytest -q 2>&1 | tail -1 && .venv/bin/ruff check . && .venv/bin/ty check 2>&1 | tail -1
.venv/bin/python -c "import tomllib; p=tomllib.load(open('pyproject.toml','rb'))['project']; print('classifiers', len(p['classifiers']), '| keywords', len(p['keywords']), '| urls', len(p['urls']))"
git status --porcelain
```
Expected: top commit is `build: add PyPI classifiers, keywords, and project URLs`; `198 passed`; both `All checks passed!`; `classifiers 11 | keywords 7 | urls 4`; clean tree.

- [ ] **Step 3: Report**

Summarize: metadata is on `main`, the wheel builds and passes `twine check`, the data payload (templates/static/schema/migration/py.typed/_skill) is confirmed in the wheel, and `examen 0.3.0` installed and ran from TestPyPI. Restate what remains deferred to launch: real PyPI publish, trusted-publishing CI workflow, and the GitHub remote.

---

## Self-Review

**Spec coverage:**
- Metadata additions (classifiers/keywords/urls, license unchanged) → Task 1.
- Build + `twine check` + wheel-payload assertion + clean-venv wheel smoke → Task 2.
- TestPyPI upload (maintainer, token in `~/.pypirc`) + from-TestPyPI install verify → Task 3.
- Non-goals (no real publish, no CI, no SPDX, no remote) → Global Constraints.
- Verification (twine check, wheel contents = the six exact paths, from-TestPyPI run, suite/ruff/ty clean) → Tasks 2, 3, 4.

**Placeholder scan:** none. The only maintainer-supplied value is the TestPyPI token, which is intentionally external and never committed.

**Consistency:** the wheel-payload paths (`examen/templates/base.html`, `examen/static/examen.css`, `examen/artifact/schema.json`, `examen/store/migrations/v1_initial.sql`, `examen/py.typed`, `examen/_skill/SKILL.md`) match the spec's corrected list; version `0.3.0`, name `examen`, and the slug `github.com/abhiksark/examen` are identical across all tasks; counts asserted (7 keywords, 11 classifiers, 4 urls) match the metadata written in Task 1.

---

## Execution outcome (2026-07-01)

Tasks 1–2 ran as written (metadata on `feat/pypi-packaging`, built and
verified locally). Task 3 (TestPyPI dry-run) was **replaced** by a maintainer
decision to publish directly to real PyPI via GitHub Actions Trusted Publishing:

- Added `.github/workflows/publish.yml` (build + `pypa/gh-action-pypi-publish`
  with `id-token: write`, `environment: pypi`), merged to `main`.
- Re-pointed the local, unpushed `v0.3.0` tag to the `main` tip so the release
  commit includes the metadata and the workflow.
- Created public repo `abhiksark/examen`, pushed `main` + `v0.3.0`.
- `gh release create v0.3.0` triggered the workflow; both jobs succeeded and
  published `0.3.0` to PyPI (OIDC, no token). Verified `pip install examen==0.3.0`
  in a clean venv.

Follow-ups: `0.3.0` CHANGELOG entry; optional GitHub `pypi` environment review
gate; revoke any unused account-wide PyPI token in favour of the trusted
publisher.
