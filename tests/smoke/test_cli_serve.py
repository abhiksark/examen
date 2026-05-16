# tests/smoke/test_cli_serve.py
"""Smoke test for `examen serve` CLI: spawns the server, hits healthz, kills it."""

from __future__ import annotations

import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("", 0))
        return int(s.getsockname()[1])


def test_examen_serve_starts_and_responds(tmp_path: Path) -> None:
    port = _free_port()
    proc = subprocess.Popen(
        [
            sys.executable, "-m", "examen.cli", "serve", str(FIXTURE),
            "--port", str(port),
            "--history-db", str(tmp_path / "h.db"),
            "--no-browser",
        ],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    try:
        # Poll until healthz is reachable (max 5s)
        deadline = time.time() + 5
        ok = False
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=0.5) as r:
                    if r.status == 200:
                        ok = True
                        break
            except OSError:
                time.sleep(0.1)
        assert ok, "server did not become healthy in 5s"
    finally:
        proc.terminate()
        proc.wait(timeout=3)
