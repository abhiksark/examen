# tests/unit/test_artifact_loader.py
"""Tests for artifact loader: schema validation, version, and cross-reference."""

from pathlib import Path

import pytest

from examen.artifact.loader import (
    ArtifactLoadError,
    SchemaVersionError,
    load_artifact,
)

FIXTURE_SMALL = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def test_load_valid_fixture():
    artifact = load_artifact(FIXTURE_SMALL)
    assert artifact["quiz_id"] == "fixture-small-01"
    assert artifact["schema_version"] == 1
    assert len(artifact["questions"]) == 5
    assert len(artifact["topics"]) == 3


def test_load_missing_file(tmp_path):
    missing = tmp_path / "nope.json"
    with pytest.raises(ArtifactLoadError, match="not found"):
        load_artifact(missing)


def test_load_corrupt_json(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not valid json")
    with pytest.raises(ArtifactLoadError, match="parse"):
        load_artifact(bad)


def test_load_missing_required_field(tmp_path):
    bad = tmp_path / "missing.json"
    bad.write_text('{"schema_version": 1, "quiz_id": "x"}')
    with pytest.raises(ArtifactLoadError, match="schema"):
        load_artifact(bad)


def test_load_wrong_schema_version(tmp_path):
    bad = tmp_path / "v2.json"
    bad.write_text('{"schema_version": 2, "quiz_id": "x"}')
    with pytest.raises(SchemaVersionError, match="schema_version"):
        load_artifact(bad)


def test_load_rejects_orphan_topic_id_in_question(tmp_path):
    """Cross-reference check: every question.topic_id must match a topics[].id."""
    import json
    # Build a minimally-valid artifact then break the cross-ref
    valid = json.loads(FIXTURE_SMALL.read_text())
    valid["questions"][0]["topic_id"] = "does_not_exist"
    bad = tmp_path / "orphan.json"
    bad.write_text(json.dumps(valid))
    with pytest.raises(ArtifactLoadError, match="topic_id"):
        load_artifact(bad)


def test_load_rejects_orphan_topic_id_in_drill(tmp_path):
    """Same cross-ref check applies to drill_questions keys."""
    import json
    valid = json.loads(FIXTURE_SMALL.read_text())
    # Add a drill bucket keyed by an unknown topic
    valid["drill_questions"]["mystery"] = []
    bad = tmp_path / "orphan_drill.json"
    bad.write_text(json.dumps(valid))
    with pytest.raises(ArtifactLoadError, match="topic_id|drill"):
        load_artifact(bad)
