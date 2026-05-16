# tests/unit/test_schema_sync.py
"""Guard against drift between runner and skill schema copies."""

from __future__ import annotations

import json
from pathlib import Path

import pytest


def test_runner_and_skill_schema_are_identical() -> None:
    runner = Path(__file__).resolve().parents[2] / "src" / "examen" / "artifact" / "schema.json"
    skill = Path(__file__).resolve().parents[2] / "skill" / "examen" / "artifact-schema.json"
    if not skill.exists():
        pytest.skip("skill copy not present (likely pre-Phase 8 environment)")
    assert json.loads(runner.read_text()) == json.loads(skill.read_text()), (
        "Skill artifact-schema.json has drifted from src/examen/artifact/schema.json. "
        "Run `make sync-schema` to fix."
    )
