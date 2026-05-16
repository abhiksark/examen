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
