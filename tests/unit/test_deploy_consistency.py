# tests/unit/test_deploy_consistency.py
"""Guard against Dockerfile/CLI drift.

The hosted-demo Dockerfile launches `examen serve` with a set of flags. If the
CLI loses one of those options (or never had it), the container crashes on
startup and the deploy silently fails. This test pins the Dockerfile's serve
flags to the actual CLI option set so the two can't drift apart.
"""

from __future__ import annotations

import re
import shlex
import tomllib
from pathlib import Path

from click.testing import CliRunner

from examen.cli import main

REPO_ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = REPO_ROOT / "Dockerfile"


def _serve_flags_in_dockerfile() -> set[str]:
    """Extract the long --flags passed to `examen serve` in the Dockerfile CMD."""
    text = DOCKERFILE.read_text(encoding="utf-8")
    # CMD is a JSON-ish exec array possibly split across lines with backslashes.
    m = re.search(r"CMD\s*\[(.*?)\]", text, re.DOTALL)
    assert m, "Dockerfile has no CMD array"
    tokens = re.findall(r'"([^"]*)"', m.group(1))
    assert "serve" in tokens, "Dockerfile CMD is not an `examen serve` invocation"
    return {t for t in tokens if t.startswith("--")}


def test_dockerfile_serve_flags_are_valid_cli_options() -> None:
    help_text = CliRunner().invoke(main, ["serve", "--help"]).output
    for flag in _serve_flags_in_dockerfile():
        assert flag in help_text, (
            f"Dockerfile passes `{flag}` to `examen serve`, but the CLI does not "
            f"accept it — the demo container would crash on startup."
        )


def test_serve_binds_all_interfaces_in_container() -> None:
    # The demo must bind 0.0.0.0 (reachable from Fly's proxy), not 127.0.0.1.
    cmd = DOCKERFILE.read_text(encoding="utf-8")
    m = re.search(r"CMD\s*\[(.*?)\]", cmd, re.DOTALL)
    assert m
    tokens = shlex.split(" ".join(re.findall(r'"([^"]*)"', m.group(1))))
    assert "--host" in tokens
    assert tokens[tokens.index("--host") + 1] == "0.0.0.0"


def test_dockerfile_installs_current_project_version() -> None:
    text = DOCKERFILE.read_text(encoding="utf-8")
    match = re.search(r"pip install --no-cache-dir examen==([0-9][^\s]*)", text)
    assert match, "Dockerfile must pin the examen PyPI package version"

    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    expected = pyproject["project"]["version"]

    assert match.group(1) == expected, (
        f"Dockerfile installs examen=={match.group(1)}, "
        f"but pyproject.toml declares {expected}"
    )
