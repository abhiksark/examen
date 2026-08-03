# Git Workflow

`main` is the always-releasable trunk and the pull-request target for normal development.

## Development

1. Inspect `git status --short --branch` and preserve unrelated modified or untracked files.
2. Update from `main`, then create a focused, short-lived branch. Use `feat/<slug>` for feature
   work and an equally clear Conventional Commit-style prefix for fixes or documentation.
3. Keep the branch limited to one coherent change. Use imperative, scoped Conventional Commit
   subjects such as `feat(card): ...`, `fix(deploy): ...`, or `docs(changelog): ...`.
4. Add or update tests with behavior changes and run the relevant targeted tests plus the full
   repository gates before opening a pull request to `main`.
5. Do not add Claude attribution to commits. Do not rewrite shared history or include unrelated
   working-tree files.

Pull requests should explain the behavior change and motivation, list verification performed,
link related issues, and identify meaningful risks. Include screenshots or self-contained result
cards for visual changes when they make review easier.

## Releases

- Use `release/vX.Y` as a short-lived stabilization branch for a minor release line.
- Cut it from `main`, accept only stabilization changes, and create `vX.Y.Z` tags from the
  reviewed release state.
- Merge release fixes back into `main` so the trunk does not lose them.
- Do not merge, tag, publish, deploy, or push a release without explicit user approval.

See [Release workflow](releases.md) for packaging and publication checks.
