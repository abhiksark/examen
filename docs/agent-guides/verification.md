# Verification Rules

Start with the narrowest useful test, then run the complete repository checks before landing
a code change.

Set up the supported development environment from the repository root:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Use focused tests while developing, for example:

```bash
.venv/bin/pytest tests/unit/test_artifact_loader.py
.venv/bin/pytest tests/smoke/test_submit_idempotent.py
```

Before landing code, run all repository gates:

```bash
make check
.venv/bin/ruff check .
git diff --check
```

`make check` first copies the source schema and example fixture into the bundled skill, then
runs `ty` and the full pytest suite. Those copy steps can modify tracked files. Inspect
`git status --short` and the resulting diff after the command; commit synchronized mirrors
only when their source contract intentionally changed. Ruff is a separate required gate and
is not included in `make check`.

Additional checks depend on scope:

- Artifact or skill changes: follow [Artifact and skill contracts](artifact-and-skill.md).
- UI changes: run `examen serve tests/fixtures/example_quiz_small.json` and inspect the changed
  flow in a browser in addition to smoke tests.
- Docker or hosted-demo CLI changes: run
  `.venv/bin/pytest tests/unit/test_deploy_consistency.py` and inspect the Docker command.
- Packaging changes: use `make dist` only when distribution validation is in scope. It deletes
  prior `dist/`, `build/`, `src/examen.egg-info`, and `.venv-build` before rebuilding.
- Documentation-only changes: run `git diff --check` and resolve each changed local Markdown
  link relative to its source file. Python gates are unnecessary unless executable commands or
  contracts changed.

Do not run deployment, hosted smoke tests, publishing, or other external state changes merely
as local verification; those require explicit scope and credentials.
