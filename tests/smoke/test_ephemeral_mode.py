# tests/smoke/test_ephemeral_mode.py
"""--ephemeral mode uses an in-memory SQLite db that does not persist to disk."""
import re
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


def test_ephemeral_app_survives_gc_between_requests():
    """The shared-cache in-memory db must survive Python GC after build_app() returns."""
    import gc

    app = build_app(artifact_path=FIXTURE, ephemeral=True)
    client = TestClient(app)

    first = client.post("/session/start")
    assert first.status_code == 200, first.text

    # Force GC. Without keeping _seed_conn alive on app.state, this would
    # collect the seed connection, dropping the only reference to the shared-cache
    # in-memory database. Subsequent requests would then 500 with "no such table".
    gc.collect()

    second = client.post("/session/start")
    assert second.status_code == 200, second.text


def test_separate_ephemeral_apps_do_not_share_session_history() -> None:
    first_client = TestClient(build_app(artifact_path=FIXTURE, ephemeral=True))
    second_client = TestClient(build_app(artifact_path=FIXTURE, ephemeral=True))

    first = first_client.post("/session/start")
    match = re.search(r"/session/([^/]+)/question/", first.text)
    assert match, "first app did not render a session"

    second_start = second_client.get("/start")
    session_id = match.group(1)
    assert session_id not in second_start.text
    assert f'href="/session/{session_id}/resume"' not in second_start.text
    assert "/resume" not in second_start.text
