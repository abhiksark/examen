# tests/smoke/test_repeat_session.py
"""Two sequential /session/start posts against the same artifact must both 200."""
from pathlib import Path

from fastapi.testclient import TestClient

from examen.serve import build_app


FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def test_repeat_session_against_same_artifact_returns_200(tmp_path: Path) -> None:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    client = TestClient(app)

    first = client.post("/session/start")
    assert first.status_code == 200, first.text

    second = client.post("/session/start")
    assert second.status_code == 200, second.text
