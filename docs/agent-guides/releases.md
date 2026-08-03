# Release Workflow

Releases use the `release/vX.Y` branch model, `vX.Y.Z` tags, curated changelog entries, and GitHub
Actions Trusted Publishing to PyPI.

## Version and package contracts

- `[project].version` in `pyproject.toml` is the package version source. Runtime
  `examen.__version__` reads installed package metadata.
- Keep the hosted-demo `examen==...` pin in `Dockerfile` aligned with the intended published
  version, and keep its `examen serve` flags valid.
- Update `CHANGELOG.md` with a concise release-level summary. Do not copy raw commit history.
- PyPI versions are immutable. Never reuse or replace a published version or release tag.
- The wheel must include templates, static assets, the artifact schema, SQLite migration,
  `py.typed`, and the bundled skill under `examen/_skill`.

## Prepare and verify

1. Inspect the worktree, branch, remote, and existing tags. Preserve unrelated files.
2. Cut `release/vX.Y` from an up-to-date `main` and make only release/stabilization changes.
3. Update the version, changelog, and Docker pin together. Review the final diff for stale
   version strings.
4. Run the full checks from [Verification rules](verification.md).
5. Run `make dist`. This recreates `.venv-build`, builds wheel and sdist files, and validates
   them with Twine. Inspect the filenames and wheel payload before publication.
6. If the hosted demo changes, build or run the container and use the hosted smoke script only
   when that external verification is explicitly in scope.

## Publish

- Do not tag, create a GitHub release, upload, deploy, or push release state without explicit
  approval.
- Create the `vX.Y.Z` tag only from the reviewed release commit. Verify the tag target before
  pushing it.
- Publishing a GitHub release triggers `.github/workflows/publish.yml`, which builds the
  distributions and publishes them to PyPI using the `pypi` environment and OIDC trusted
  publishing. Treat this as the normal publication path.
- `make publish` is a manual Twine path requiring configured credentials; do not use it when the
  GitHub release workflow is intended.
- After publication, verify the workflow result and install the exact version in a clean
  environment. Merge stabilization changes back into `main`.
