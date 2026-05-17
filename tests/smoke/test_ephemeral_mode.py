# tests/smoke/test_ephemeral_mode.py
"""--ephemeral mode uses an in-memory SQLite db that does not persist to disk."""
from pathlib import Path

from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def test_ephemeral_app_uses_in_memory_db_and_serves_quiz():
    app = build_app(artifact_path=FIXTURE, ephemeral=True)
    client = TestClient(app)

    start = client.post("/session/start")
    assert start.status_code == 200, start.text

    # The db url stored on app.state should reference in-memory storage.
    assert "memory" in app.state.db_url.lower()
