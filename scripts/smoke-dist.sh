#!/usr/bin/env bash
# scripts/smoke-dist.sh
# Install the freshly built wheel into an isolated environment and verify the
# runtime, migrations, bundled skill, and artifact validator from that wheel.

set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
wheel_files=("$repo_root"/dist/examen-*.whl)
sdist_files=("$repo_root"/dist/examen-*.tar.gz)

if [[ ${#wheel_files[@]} -ne 1 || ! -f "${wheel_files[0]}" ]]; then
  echo "ERROR: expected exactly one examen wheel under dist/" >&2
  exit 1
fi
if [[ ${#sdist_files[@]} -ne 1 || ! -f "${sdist_files[0]}" ]]; then
  echo "ERROR: expected exactly one examen sdist under dist/" >&2
  exit 1
fi

if tar -tzf "${sdist_files[0]}" | grep -F '/docs/superpowers/' >/dev/null; then
  echo "ERROR: private planning files leaked into the source distribution" >&2
  exit 1
fi

smoke_root="$(mktemp -d "${TMPDIR:-/tmp}/examen-dist-smoke.XXXXXX")"
cleanup() {
  find "$smoke_root" -depth -delete
}
trap cleanup EXIT

python3 -m venv "$smoke_root/venv"
"$smoke_root/venv/bin/pip" install --disable-pip-version-check "${wheel_files[0]}"
"$smoke_root/venv/bin/examen" skill install --dest "$smoke_root/skills"
"$smoke_root/venv/bin/examen" validate \
  "$smoke_root/skills/examen/examples/example_quiz.json"

"$smoke_root/venv/bin/python" - <<'PY'
from importlib import resources
from pathlib import Path
from tempfile import TemporaryDirectory

from examen.artifact.loader import parse_artifact
from examen.store.schema import SCHEMA_VERSION, open_db

package = resources.files("examen")
required = (
    "artifact/schema.json",
    "store/migrations/v1_initial.sql",
    "store/migrations/v2_session_snapshots.sql",
    "templates/results.html",
    "static/examen.css",
    "_skill/SKILL.md",
    "py.typed",
)
missing = [path for path in required if not package.joinpath(*path.split("/")).is_file()]
if missing:
    raise SystemExit(f"wheel is missing required package data: {missing}")
if SCHEMA_VERSION != 2:
    raise SystemExit(f"unexpected history schema version: {SCHEMA_VERSION}")

parse_artifact(
    package.joinpath("_skill/examples/example_quiz.json").read_text(encoding="utf-8"),
    source="installed bundled example",
)
with TemporaryDirectory(prefix="examen-migration-smoke-") as temp_dir:
    connection = open_db(Path(temp_dir) / "history.db")
    try:
        version = connection.execute(
            "SELECT value FROM schema_meta WHERE key = 'schema_version'"
        ).fetchone()[0]
        if version != str(SCHEMA_VERSION):
            raise SystemExit(f"fresh database migrated to schema {version!r}")
    finally:
        connection.close()
PY

test -f "$smoke_root/skills/examen/SKILL.md"
echo "Distribution smoke test passed."
