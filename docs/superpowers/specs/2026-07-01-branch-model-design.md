# Examen — branch model for a public-ready repo

## Context

Examen is heading for a public GitHub + PyPI launch, but its git topology is not
public-presentable:

- **No `main`, no remote.** The repo is purely local.
- **`master` is a dead stub** at commit #2 ("plan: implementation plan for
  Examen v0.1.0"), forked from the real work long ago.
- The **de-facto trunk is a branch confusingly named `feat/v0.2-ui-redesign`** —
  a single linear line of 108 commits that holds *both* release tags (`v0.1.0`,
  `v0.2.0` are ancestors of its tip) plus **42 unreleased commits** past
  `v0.2.0` (the share-card, `revise`, the skill/code-review-graph rewrite, and
  the retention-review feature as the clean top 5 commits).
- `feat/v0.1.0-initial` is a stale, superseded feature branch.
- The working tree carries **uncommitted launch-prep WIP**: `README.md`,
  `skill/examen/SKILL.md`, `src/examen/artifact/{schema.json,loader.py,types.py}`,
  the `tests/fixtures/example_quiz_small.json` drills fixture, additive cases in
  `tests/smoke/test_submit_and_advance.py` and `tests/unit/test_artifact_loader.py`,
  and untracked `AGENTS.md`.

The retention-review feature is **not tangled** with anything — it is the clean
linear tip. The real gap is the absence of a sane, named trunk.

## Goal

Adopt a **`main` + `release/*` + `feat/*`** branch model, and reconcile the
current state into it with the least surgery and zero history rewrite, so the
repo is presentable and releasable when it goes public.

## The model

- **`main`** — the always-releasable trunk and the public default branch.
  Feature branches merge here. Tags are cut from release branches, not here.
- **`release/vX.Y`** — cut from `main` when preparing a release line; only
  stabilization fixes land on it; the `vX.Y.Z` tag is created here. Short-lived,
  one per minor line. Fixes made on a release branch merge back to `main`.
- **`feat/<slug>`** — branched from `main`, merged back to `main` when the work
  is done and green. Short-lived.

No `develop` branch — unnecessary overhead for a solo, trunk-based flow.

## Approach — adopt-in-place

`feat/v0.2-ui-redesign` already *is* the trunk, so we promote it rather than
rebuild it.

1. **Land the WIP via the new flow.** From the current tip, branch
   `feat/launch-prep`, commit the uncommitted WIP as 2–3 logical commits
   (grouped by concern: schema/loader/types + fixture + their tests; docs
   README/SKILL/AGENTS), verify green, then merge `feat/launch-prep` into the
   trunk. This exercises the `feat/*` convention from day one and keeps the
   trunk's history intentional. Every commit uses a scoped `git add` — the
   existing feature commits and unrelated files are never swept in.
2. **Rename the trunk:** `feat/v0.2-ui-redesign` → `main`.
3. **Retire the stubs:** rename `master` → `master-legacy` (kept, not deleted,
   so nothing is lost); delete the superseded `feat/v0.1.0-initial` once
   confirmed it holds nothing unique (`git branch -d` / verify no unmerged
   commits first).
4. **Cut the release line:** branch `release/v0.3` from `main` and create the
   launch tag there (recommended `v0.3.0` — the 42 unreleased commits are well
   past a patch; the exact number is deferred to the separate versioning
   decision). Existing `v0.1.0` / `v0.2.0` tags are preserved untouched.
5. **Document the model** in `CONTRIBUTING.md` (a short "Branching" section) so a
   public contributor knows main/release/feat and where to open PRs.

## Non-goals

- **No history rewrite / replay.** We do not rebuild `main` from `v0.2.0` or
  re-land the 42 commits as curated branches — the linear history is preserved
  as-is (the bundled scoring refactor in `094ff89` stays where it is, per the
  earlier decision).
- **No `develop` branch.**
- **No remote push here.** Creating the GitHub remote and pushing is part of the
  separate launch-ops sequence, not this change.
- **No retroactive `feat/retention-review` branch** — the feature is already on
  the trunk; extracting it buys nothing.

## Reversibility & risk

Everything here is low-risk and local: branch renames and creations are cheap and
reversible, `master` is renamed (not deleted) so nothing is lost, and there is no
remote to force-push. The only content change is committing WIP that already
exists in the working tree, done as scoped commits.

## Verification

- After migration: `git branch` shows `main`, `master-legacy`, and (transiently)
  `release/v0.3`; `git log --oneline -1 main` is the former trunk tip; `v0.1.0`,
  `v0.2.0` tags still resolve.
- The full suite passes on `main` (`.venv/bin/pytest`), and a **clean checkout of
  `main`** passes in isolation (the check already used this session), proving the
  WIP was committed consistently.
- `ruff check .` and `ty check` clean.
- `CONTRIBUTING.md` documents the three branch types.

## Open decision deferred elsewhere

- Exact launch version number (`v0.3.0` vs other) — decision #2 on the
  public-ready list, resolved when cutting `release/*`.
