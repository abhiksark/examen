# tests/smoke/test_ui_render.py
"""Smoke tests for rendered HTML contracts across the redesigned UI."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from examen.serve import build_app

FIXTURE = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    app = build_app(artifact_path=FIXTURE, history_db_path=tmp_path / "h.db")
    return TestClient(app)


def test_theme_bootstrap_in_head_before_stylesheet(client: TestClient) -> None:
    """The bootstrap script must load before the stylesheet to prevent FOUC."""
    r = client.get("/start")
    html = r.text
    head_chunk = html.split("</head>")[0]
    assert "theme-bootstrap.js" in head_chunk
    bootstrap_pos = head_chunk.find("theme-bootstrap.js")
    stylesheet_pos = head_chunk.find("examen.css")
    assert bootstrap_pos != -1 and stylesheet_pos != -1
    assert bootstrap_pos < stylesheet_pos


def test_theme_toggle_present_in_header(client: TestClient) -> None:
    r = client.get("/start")
    assert 'class="theme-toggle"' in r.text


def test_start_screen_has_eight_minutes_line(client: TestClient) -> None:
    r = client.get("/start")
    assert "minutes" in r.text
    # Post-merge copy: confidence is rated alongside, not locked-before.
    assert "Confidence rated alongside" in r.text


def test_start_screen_has_begin_button(client: TestClient) -> None:
    r = client.get("/start")
    # The verbatim button label is "Begin"
    assert "Begin" in r.text
    assert 'hx-post="/session/start"' in r.text


def test_start_screen_no_bead_row(client: TestClient) -> None:
    r = client.get("/start")
    assert 'class="bead-row"' not in r.text


def test_question_screen_has_bead_row(client: TestClient) -> None:
    r = client.post("/session/start")
    assert 'class="bead-row"' in r.text


def test_question_screen_has_five_chips_and_answer_options(client: TestClient) -> None:
    r = client.post("/session/start")
    # 5 confidence chips with values 1..5
    for n in range(1, 6):
        assert f'value="{n}"' in r.text
    assert 'name="confidence"' in r.text
    # Answer options visible on the same screen (no two-stage gate any more).
    assert 'name="choice"' in r.text


def test_question_screen_has_topic_label(client: TestClient) -> None:
    r = client.post("/session/start")
    assert 'class="question__topic"' in r.text


def test_question_screen_submit_button_starts_disabled(client: TestClient) -> None:
    r = client.post("/session/start")
    assert 'id="submit-btn" disabled' in r.text


def test_question_screen_has_code_block_with_actual_source(
    client: TestClient, tmp_path: Path
) -> None:
    # We need the artifact's repo.root to point somewhere with real files for this test.
    # The fixture references src/auth/session.py etc; we create those under a temp repo
    # and rebuild the app with a tweaked artifact.
    import json as _json
    artifact = _json.loads(FIXTURE.read_text())
    repo_dir = tmp_path / "repo"
    for sub in ("auth", "billing", "api"):
        (repo_dir / "src" / sub).mkdir(parents=True)
    for rel in (
        "src/auth/session.py", "src/auth/middleware.py",
        "src/billing/invoice.py",
        "src/api/users.py", "src/api/serializers.py",
    ):
        (repo_dir / rel).write_text(
            "\n".join([f"# line {i}" for i in range(1, 71)]) + "\n"
        )
    artifact["repo"]["root"] = str(repo_dir)
    artifact_path = tmp_path / "quiz.json"
    artifact_path.write_text(_json.dumps(artifact))

    app = build_app(artifact_path=artifact_path, history_db_path=tmp_path / "h.db")
    c = TestClient(app)
    r = c.post("/session/start")
    assert 'class="code-block"' in r.text
    # actual source lines from the temp repo
    assert "# line 12" in r.text


def test_question_screen_code_block_degrades_when_file_missing(client: TestClient) -> None:
    r = client.post("/session/start")
    if "(file not available" in r.text:
        assert "src/" in r.text  # the path is mentioned in the note


def _complete_session(client: TestClient) -> str:
    """Walk through the whole fixture quiz, answering everything. Returns session_id."""
    import re as _re
    seen_session = None
    r = client.post("/session/start")
    while True:
        m = _re.search(r"/session/([^/]+)/question/([^/]+)/submit", r.text)
        if not m:
            break  # hit results
        seen_session = m.group(1)
        qid = m.group(2)
        # Pick first MC option or first blast_radius candidate
        choice_m = _re.search(r'name="choice"\s+value="([^"]+)"', r.text)
        if not choice_m:
            break
        r = client.post(
            f"/session/{seen_session}/question/{qid}/submit",
            data={"choice": choice_m.group(1), "confidence": "3"},
            follow_redirects=True,
        )
    assert seen_session is not None
    return seen_session


def test_results_screen_has_heatmap(client: TestClient) -> None:
    sid = _complete_session(client)
    r = client.get(f"/session/{sid}/results")
    assert r.status_code == 200
    assert 'class="heatmap"' in r.text
    assert "Confidence × correctness" in r.text


def test_results_screen_has_topic_cards(client: TestClient) -> None:
    sid = _complete_session(client)
    r = client.get(f"/session/{sid}/results")
    assert 'class="topic-card' in r.text
