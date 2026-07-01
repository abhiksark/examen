# Branch-Model Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task (this is sequential git surgery on a live local repo, NOT parallelizable — do NOT use subagent-driven-development). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reconcile the current tangled git topology into a clean `main` + `release/*` + `feat/*` model with zero history rewrite, landing the outstanding launch-prep WIP as intentional commits along the way.

**Architecture:** Adopt-in-place. The branch confusingly named `feat/v0.2-ui-redesign` already *is* the linear trunk (holds both release tags plus 42 unreleased commits), so we promote it to `main` by renaming rather than rebuilding. The WIP is first committed on a throwaway `feat/launch-prep` branch and fast-forwarded onto the trunk (rehearsing the `feat/*` convention), then the trunk is renamed, the dead stubs retired, the contributor guide added, and a `release/v0.3` line cut with the launch tag.

**Tech Stack:** git (local only, no remote), Python 3.11+, pytest, ruff, ty. Source spec: `docs/superpowers/specs/2026-07-01-branch-model-design.md` (committed `0a3cc78`).

## Global Constraints

- **No history rewrite.** No `rebase`, `filter-branch`, `filter-repo`, `commit --amend` of existing commits, or cherry-pick-replay. The linear history is preserved exactly; the bundled scoring refactor in `094ff89` stays where it is.
- **Scoped adds only.** Every commit uses `git add <explicit paths>`. NEVER `git add -A`, `git add -a`, `git add .`, or `git commit -a`. The retention-feature commits and any file not named in a task must never be swept in.
- **No AI/assistant mention in commit messages.** No `Co-Authored-By` trailer (single author). Plain conventional-commit subjects only.
- **No remote operations.** No `git push`, no `git remote add`. Creating the GitHub remote is a separate launch-ops step, out of scope here.
- **Never stage `docs/ROADMAP.md`.** It is local-only (ignored via `.git/info/exclude`); scoped adds already exclude it, but never name it in an `add`.
- **CONTRIBUTING.md register:** plain professional prose. No em dashes. Parallel list items (every branch bullet answers the same question in the same form).
- **Everything is reversible.** The repo is purely local; branch renames/creations are cheap, `master` is renamed (not deleted), and `git reflog` plus the safety tag from Task 1 recover any misstep.
- **Verify the WIP is untouched between tasks.** Tasks 1 and 2 are the only ones that may alter the working tree; Tasks 3–6 operate on refs only and must leave a clean tree.

## Starting State (verified 2026-07-01)

- Branches: `feat/v0.2-ui-redesign` (trunk, HEAD = `0a3cc78`), `master` (dead stub, `027f003`), `feat/v0.1.0-initial` (`09a1d41`, **0 commits not already in trunk** — fully contained).
- Tags: `v0.1.0`, `v0.2.0` (both annotated; both ancestors of HEAD; `v0.2.0` = `0731d58`).
- No remote. No `main`, `master-legacy`, or `release/v0.3` branch exists yet.
- WIP in the working tree (11 files): one coherent change — restrict the question-type enum to `mc`/`blast_radius` and require exactly four options on multiple-choice questions — plus a docs tail. See Task 2 for the exact grouping.

---

## Task 1: Safety snapshot

**Refs:**
- Create: lightweight tag `pre-migration-snapshot` on the current trunk tip.

**Purpose:** One named anchor so any later step is recoverable by name, not just by reflog. Cheap insurance for live git surgery.

- [ ] **Step 1: Record the current ref hashes (for the record, not committed)**

```bash
git rev-parse --short feat/v0.2-ui-redesign master feat/v0.1.0-initial
```
Expected: three short hashes, `feat/v0.2-ui-redesign` = `0a3cc78`.

- [ ] **Step 2: Create the safety tag on the trunk tip**

```bash
git tag pre-migration-snapshot feat/v0.2-ui-redesign
```

- [ ] **Step 3: Verify the tag resolves to the trunk tip**

```bash
git rev-parse --short pre-migration-snapshot
```
Expected: `0a3cc78`.

- [ ] **Step 4: Confirm the WIP is still present and untouched**

```bash
git status --porcelain
```
Expected: the same 10 ` M` lines plus 2 `??` lines (`AGENTS.md`, `docs/superpowers/plans/2026-06-30-examen-retention-review-implementation.md`). This plan file `docs/superpowers/plans/2026-07-01-branch-model-migration.md` also appears as `??` — expected, it is committed in Task 2.

**Rollback for the whole migration:** at any point, `git checkout feat/v0.2-ui-redesign` (or `main` once renamed) then `git reset --hard pre-migration-snapshot` restores the trunk tip; branch renames are undone by renaming back. Delete the tag at the very end only after acceptance (Task 7).

---

## Task 2: Land the WIP on `feat/launch-prep` and fast-forward onto the trunk

**Refs / files:**
- Create then delete: branch `feat/launch-prep` (cut from the trunk tip).
- Commit (feat): `src/examen/artifact/schema.json`, `src/examen/artifact/types.py`, `src/examen/artifact/loader.py`, `skill/examen/artifact-schema.json`, `skill/examen/examples/example_quiz.json`, `tests/fixtures/example_quiz_small.json`, `tests/unit/test_artifact_loader.py`.
- Commit (test): `tests/smoke/test_submit_and_advance.py`.
- Commit (docs): `README.md`, `skill/examen/SKILL.md`, `AGENTS.md`, `docs/superpowers/plans/2026-06-30-examen-retention-review-implementation.md`, `docs/superpowers/plans/2026-07-01-branch-model-migration.md`.

**Note on `feat/launch-prep`:** with a linear trunk the merge back is a fast-forward, so the resulting history is identical to committing directly on the trunk. The branch exists to rehearse the `feat/*` workflow (branch → commit → merge → delete) per the approved spec; it is deliberate ceremony, not a history artifact.

**Note on the skill mirror:** `skill/examen/artifact-schema.json` and `skill/examen/examples/example_quiz.json` are `make sync-schema` / `make sync-example` copies of `src/examen/artifact/schema.json` and `tests/fixtures/example_quiz_small.json`. The WIP already has both sides in sync (identical diffs); Step 4 verifies this rather than re-running the copy.

- [ ] **Step 1: Create and switch to the feature branch from the trunk tip**

```bash
git switch -c feat/launch-prep feat/v0.2-ui-redesign
```
Expected: `Switched to a new branch 'feat/launch-prep'`.

- [ ] **Step 2: Stage the contract-tightening change (scoped)**

```bash
git add src/examen/artifact/schema.json src/examen/artifact/types.py \
        src/examen/artifact/loader.py \
        skill/examen/artifact-schema.json skill/examen/examples/example_quiz.json \
        tests/fixtures/example_quiz_small.json tests/unit/test_artifact_loader.py
```

- [ ] **Step 3: Confirm exactly those seven files are staged and nothing else**

```bash
git status --porcelain
```
Expected: those 7 paths prefixed `M ` / `A ` in the staged (first) column; the remaining WIP files still unstaged (` M` / `??`). If any unexpected path is staged, `git restore --staged <path>` before committing.

- [ ] **Step 4: Verify the skill mirror is in sync with its source**

```bash
diff -q src/examen/artifact/schema.json skill/examen/artifact-schema.json
diff -q tests/fixtures/example_quiz_small.json skill/examen/examples/example_quiz.json
```
Expected: no output from either (files identical). If they differ, run `make sync-schema && make sync-example`, then re-stage the two skill paths.

- [ ] **Step 5: Commit the contract change**

```bash
git commit -m "feat(artifact): restrict question types to mc/blast_radius and require 4-option MC

Drop predict_output from the schema enum and Question type until a safe
execution sandbox exists, and enforce that multiple-choice questions carry
exactly four options with ids a/b/c/d and a correct id that names one of
them. The runner cannot render or grade predict_output, and the UI assumes
four options."
```

- [ ] **Step 6: Run the suite to confirm the contract change is green**

```bash
.venv/bin/pytest -q
```
Expected: all tests pass (the three new rejection tests in `test_artifact_loader.py` included). If red, stop and diagnose before continuing.

- [ ] **Step 7: Validate the shipped example still conforms**

```bash
.venv/bin/examen validate skill/examen/examples/example_quiz.json
```
Expected: exit 0 (valid). If the binary is not on the venv path, use `.venv/bin/python -m examen validate skill/examen/examples/example_quiz.json`.

- [ ] **Step 8: Stage and commit the weighted-scores smoke test**

```bash
git add tests/smoke/test_submit_and_advance.py
git commit -m "test(scoring): pin importance-weighted scores stay normalized

A high question weight must move the average without pushing overall or
topic scores above 1.0."
```

- [ ] **Step 9: Run the new smoke test to confirm it passes**

```bash
.venv/bin/pytest tests/smoke/test_submit_and_advance.py -q
```
Expected: all pass, including `test_weighted_scores_are_normalized`.

- [ ] **Step 10: Stage and commit the docs tail (scoped)**

```bash
git add README.md skill/examen/SKILL.md AGENTS.md \
        docs/superpowers/plans/2026-06-30-examen-retention-review-implementation.md \
        docs/superpowers/plans/2026-07-01-branch-model-migration.md
git commit -m "docs: note predict_output is schema-rejected; add AGENTS and plan docs

Update README and the generator SKILL to say the schema now rejects
predict_output (not merely reserves it), add the AGENTS.md contributor
pointer, and check in the retention-review and branch-model plan docs."
```

- [ ] **Step 11: Confirm the working tree is now clean**

```bash
git status --porcelain
```
Expected: empty output. (If `docs/ROADMAP.md` ever appears here, do NOT add it — it should stay ignored.)

- [ ] **Step 12: Fast-forward the trunk onto the feature branch and delete it**

```bash
git switch feat/v0.2-ui-redesign
git merge --ff-only feat/launch-prep
git branch -d feat/launch-prep
```
Expected: `merge` reports `Fast-forward` and updates the trunk to the docs commit; `branch -d` reports `Deleted branch feat/launch-prep`.

- [ ] **Step 13: Verify the trunk now carries the three new commits in order**

```bash
git log --oneline -4
```
Expected (top to bottom): the `docs:` commit, the `test(scoring):` commit, the `feat(artifact):` commit, then `0a3cc78` (the spec commit). `git status --porcelain` is still empty.

**Rollback:** `git reset --hard pre-migration-snapshot` on the trunk drops all three commits; the WIP would need re-staging from that point.

---

## Task 3: Rename the trunk to `main`

**Refs:**
- Rename: `feat/v0.2-ui-redesign` → `main`.

- [ ] **Step 1: Confirm you are on the trunk with a clean tree**

```bash
git status -sb
```
Expected: header `## feat/v0.2-ui-redesign`, no file lines.

- [ ] **Step 2: Rename the current branch to `main`**

```bash
git branch -m feat/v0.2-ui-redesign main
```
(Being on the branch, `git branch -m main` also works; the two-arg form is explicit.)

- [ ] **Step 3: Verify the rename**

```bash
git branch --show-current
git rev-parse --short main
git rev-parse --short feat/v0.2-ui-redesign 2>&1 | tail -1
```
Expected: current branch `main`; `main` resolves to the docs-commit tip from Task 2; the third command errors (`unknown revision`) because the old name is gone.

- [ ] **Step 4: Confirm the release tags still resolve to their original commits**

```bash
git rev-parse --short "v0.1.0^{commit}" && git rev-parse --short "v0.2.0^{commit}"
```
Expected: two hashes, `v0.2.0` = `0731d58`. (Tags are commit-anchored, so the branch rename does not move them.)

**Rollback:** `git branch -m main feat/v0.2-ui-redesign`.

---

## Task 4: Retire the dead stubs

**Refs:**
- Rename: `master` → `master-legacy` (kept, not deleted).
- Delete: `feat/v0.1.0-initial` (safe: 0 unmerged commits).

- [ ] **Step 1: Re-confirm `feat/v0.1.0-initial` has nothing unique before deleting**

```bash
git log --oneline feat/v0.1.0-initial --not main
```
Expected: empty output (every commit on it is already on `main`). If this is NOT empty, STOP and report — do not delete.

- [ ] **Step 2: Rename `master` to `master-legacy`**

```bash
git branch -m master master-legacy
```

- [ ] **Step 3: Delete the superseded feature branch (safe delete)**

```bash
git branch -d feat/v0.1.0-initial
```
Expected: `Deleted branch feat/v0.1.0-initial (was 09a1d41).` `-d` (not `-D`) will refuse if Step 1 was wrong, which is the intended guard.

- [ ] **Step 4: Verify the branch list**

```bash
git branch
```
Expected: exactly `main` (starred) and `master-legacy`. No `master`, no `feat/*`.

**Rollback:** `git branch -m master-legacy master`; `git branch feat/v0.1.0-initial 09a1d41`.

---

## Task 5: Document the model in `CONTRIBUTING.md`

**Files:**
- Create: `CONTRIBUTING.md` (on `main`).

**Register:** plain professional prose, no em dashes, parallel branch bullets. This lands before the release cut (Task 6) so the `release/v0.3` snapshot includes the contributor guide.

- [ ] **Step 1: Create `CONTRIBUTING.md` with exactly this content**

```markdown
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
```

- [ ] **Step 2: Stage and commit it**

```bash
git add CONTRIBUTING.md
git commit -m "docs: add CONTRIBUTING with the main/release/feat branch model"
```

- [ ] **Step 3: Verify the file is committed and documents all three branch types**

```bash
git show --stat HEAD | head -5
grep -E '^\- `(main|release/vX\.Y|feat/<slug>)`' CONTRIBUTING.md
```
Expected: the commit lists `CONTRIBUTING.md`; the grep returns all three bullet lines.

**Rollback:** `git reset --hard HEAD~1` (drops only this commit) then `rm CONTRIBUTING.md`.

---

## Task 6: Cut `release/v0.3`, bump the version, and tag the launch

**Refs / files:**
- Create: branch `release/v0.3` (from `main`).
- Modify: `pyproject.toml:7`, `src/examen/templates/landing.html:70`.
- Create: annotated tag `v0.3.0` (matching the existing annotated-tag style) on `release/v0.3`.
- Fast-forward: `main` up to the version-bump commit.

**Version decision gate:** the spec defers the exact launch number (recommended `0.3.0`; the 42 unreleased commits are well past a patch). This task is executed inline with the user present — confirm the number before Step 3, and substitute it for `0.3.0` everywhere below if it changes. `git version_check` note: the current `pyproject.toml` version is `0.2.0`, and `src/examen/__init__.py` derives `__version__` from installed metadata, so only `pyproject.toml` and the hardcoded footer in `landing.html` carry a literal version to bump.

- [ ] **Step 1: Create the release branch from `main` and switch to it**

```bash
git switch -c release/v0.3 main
```
Expected: `Switched to a new branch 'release/v0.3'`.

- [ ] **Step 2: Confirm the only literal `0.2.0` strings are the two to bump**

```bash
grep -rn '0\.2\.0' pyproject.toml src/examen/ | grep -v CHANGELOG
```
Expected: exactly two lines — `pyproject.toml:7` and `src/examen/templates/landing.html:70`. (CHANGELOG is historical and is not bumped here.)

- [ ] **Step 3: Bump `pyproject.toml`**

Change line 7 from:
```toml
version = "0.2.0"
```
to:
```toml
version = "0.3.0"
```

- [ ] **Step 4: Bump the landing-page footer**

In `src/examen/templates/landing.html:70`, change the leading `v0.2.0` to `v0.3.0` (the rest of the footer line is unchanged).

- [ ] **Step 5: Confirm no stale `0.2.0` literal remains in shipped code**

```bash
grep -rn '0\.2\.0' pyproject.toml src/examen/ | grep -v CHANGELOG
```
Expected: empty output.

- [ ] **Step 6: Run the suite green after the bump**

```bash
.venv/bin/pytest -q
```
Expected: all pass.

- [ ] **Step 7: Commit the bump on the release branch**

```bash
git add pyproject.toml src/examen/templates/landing.html
git commit -m "chore(release): bump version to 0.3.0"
```

- [ ] **Step 8: Create the annotated launch tag (matches v0.1.0/v0.2.0 style)**

```bash
git tag -a v0.3.0 -m "Examen 0.3.0"
```

- [ ] **Step 9: Verify the tag is annotated and points at the bump commit**

```bash
git cat-file -t v0.3.0
git rev-parse --short "v0.3.0^{commit}" && git rev-parse --short release/v0.3
```
Expected: `tag`; the two hashes are equal (the bump commit).

- [ ] **Step 10: Fast-forward `main` to include the version bump**

```bash
git switch main
git merge --ff-only release/v0.3
```
Expected: `Fast-forward`; `main` now points at the tagged bump commit.

- [ ] **Step 11: Verify the end-state branch and tag topology**

```bash
git branch
git tag -l
git rev-parse --short main "v0.3.0^{commit}"
```
Expected: branches `main` (starred), `master-legacy`, `release/v0.3`; tags `v0.1.0`, `v0.2.0`, `v0.3.0`; `main` and `v0.3.0` resolve to the same commit.

**Rollback:** `git tag -d v0.3.0`; `git switch main && git reset --hard HEAD~1`; `git branch -D release/v0.3`; revert the two file edits.

---

## Task 7: Whole-migration acceptance

**Purpose:** Run the spec's Verification checklist end to end and prove `main` is self-consistent (not propped up by the working tree).

- [ ] **Step 1: Branch and tag topology matches the spec**

```bash
git branch && echo '---' && git tag -l
```
Expected: branches `main`, `master-legacy`, `release/v0.3`; tags `v0.1.0`, `v0.2.0`, `v0.3.0`. No `feat/*`, no `master`.

- [ ] **Step 2: Working tree is clean on `main`**

```bash
git status --porcelain
```
Expected: empty.

- [ ] **Step 3: Full suite passes on `main`**

```bash
.venv/bin/pytest -q
```
Expected: all pass.

- [ ] **Step 4: Linter and type checker are clean**

```bash
.venv/bin/ruff check . && .venv/bin/ty check
```
Expected: both report no errors.

- [ ] **Step 5: Clean-checkout isolation check (proves the WIP was committed consistently)**

```bash
tmp=$(mktemp -d) && git worktree add "$tmp" main >/dev/null 2>&1 && \
  ( cd "$tmp" && python -m venv .venv && .venv/bin/pip install -q -e . && .venv/bin/pip install -q pytest && .venv/bin/pytest -q ) ; \
  git worktree remove --force "$tmp"
```
Expected: the suite passes inside the isolated worktree checkout of `main`. (If the project pins dev deps, install those instead of bare `pytest`; the point is a from-scratch checkout, no dirty tree.)

- [ ] **Step 6: `CONTRIBUTING.md` documents the three branch types**

```bash
grep -cE '^\- `(main|release/vX\.Y|feat/<slug>)`' CONTRIBUTING.md
```
Expected: `3`.

- [ ] **Step 7: Remove the safety tag now that acceptance passed**

```bash
git tag -d pre-migration-snapshot
```
Expected: `Deleted tag 'pre-migration-snapshot'`. (Skip this step and keep the tag if you want the anchor until the GitHub remote exists.)

- [ ] **Step 8: Report the final state to the user**

Summarize: `main` is the trunk (default branch for the future remote), `release/v0.3` holds the `v0.3.0` tag, `master-legacy` is parked, the launch-prep WIP landed as three commits, and history was never rewritten. Note the remaining out-of-scope launch-ops steps (create the GitHub remote, push, set `main` as the default branch, publish to PyPI) — none were performed here.

---

## Self-Review

**Spec coverage:**
- Adopt `main`/`release/*`/`feat/*` model → Tasks 3, 6; documented in Task 5.
- Land WIP as 2–3 logical commits via `feat/launch-prep`, scoped adds → Task 2 (3 commits: feat / test / docs).
- Rename trunk → `main` → Task 3.
- Retire `master` → `master-legacy`, delete `feat/v0.1.0-initial` after safety check → Task 4.
- Cut `release/v0.3`, preserve `v0.1.0`/`v0.2.0`, create launch tag (version deferred, gated) → Task 6.
- Document in `CONTRIBUTING.md` → Task 5.
- No history rewrite / no `develop` / no remote push / no retro feature branch → Global Constraints.
- Verification (branch state, clean-checkout passes, ruff/ty clean, CONTRIBUTING documents three types) → Task 7.

**Placeholder scan:** none. The one deferred value (launch version) is a concrete default `0.3.0` behind an explicit confirmation gate in Task 6, not a fill-in-later.

**Consistency:** branch/tag/file names are identical across tasks (`feat/launch-prep`, `main`, `master-legacy`, `release/v0.3`, `v0.3.0`, `pre-migration-snapshot`); the two version-bump sites (`pyproject.toml:7`, `landing.html:70`) match the verified grep; the ordering (document before release cut) is a deliberate, noted improvement over the spec's list order so the release snapshot carries `CONTRIBUTING.md`.
