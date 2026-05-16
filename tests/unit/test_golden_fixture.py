# tests/unit/test_golden_fixture.py
"""The skill's example artifact must validate against the runner's schema."""

from __future__ import annotations

from pathlib import Path

import pytest


def test_skill_example_validates() -> None:
    from examen.artifact.loader import load_artifact

    example = (
        Path(__file__).resolve().parents[2]
        / "skill" / "examen" / "examples" / "example_quiz.json"
    )
    if not example.exists():
        pytest.skip("skill example not present")
    data = load_artifact(example)
    assert data["schema_version"] == 1
