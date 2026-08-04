# Release Workflow

Releases use the `release/vX.Y` branch model, `vX.Y.Z` tags, curated changelog entries, and GitHub
Actions Trusted Publishing to PyPI.

## Version and package contracts

- `[project].version` in `pyproject.toml` is the package version source. Runtime
  `examen.__version__` reads installed package metadata.
- Keep the hosted-demo `examen==...` pin in `Dockerfile` and the landing-page footer version
  aligned with the intended published version. Keep the container's `examen serve` flags valid.
- Update `CHANGELOG.md` with a concise release-level summary. Do not copy raw commit history.
- PyPI versions are immutable. Never reuse or replace a published version or release tag.
- The wheel must include templates, static assets, the artifact schema, SQLite migrations,
  `py.typed`, and the bundled skill under `examen/_skill`.

## Prepare and verify

1. Inspect the worktree, branch, remote, and existing tags. Preserve unrelated files.
2. Cut `release/vX.Y` from an up-to-date `main` and make only release/stabilization changes.
3. Update the version, changelog, and Docker pin together. Review the final diff for stale
   version strings.
4. Run the full checks from [Verification rules](verification.md).
5. Run `make dist`. This recreates `.venv-build`, builds wheel and sdist files, validates them
   with Twine, installs the wheel in isolation, validates the installed skill example, and opens
   a freshly migrated database. Inspect the filenames and payloads before publication.
6. If the hosted demo changes, build or run the container and use the hosted smoke script only
   when that external verification is explicitly in scope.

## Publish

- Do not tag, create a GitHub release, upload, deploy, or push release state without explicit
  approval.
- Create the `vX.Y.Z` tag only from the reviewed release commit. Verify the tag target before
  pushing it.
- Publishing a GitHub release triggers `.github/workflows/publish.yml`, which builds the
  distributions and publishes them to PyPI using the `pypi` environment and OIDC trusted
  publishing. Before building, it checks out the release tag, verifies that the tag matches
  the package version, runs `make check`, rejects unsynchronized generated mirrors, and runs
  `make dist` for build and Twine validation. Treat this as the normal publication path.
- `make publish` is a manual Twine path requiring configured credentials; do not use it when the
  GitHub release workflow is intended.
- After publication, verify the workflow result and install the exact version in a clean
  environment. Merge stabilization changes back into `main`.
