# tests/smoke/test_healthz.py
"""/healthz returns 200 with body 'ok' — used by Fly.io health checks."""
from pathlib import Path

from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def test_healthz_returns_ok():
    app = build_app(artifact_path=FIXTURE, ephemeral=True)
    client = TestClient(app)
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.text == "ok"
