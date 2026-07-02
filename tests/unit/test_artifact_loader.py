# tests/unit/test_artifact_loader.py
"""Tests for artifact loader: schema validation, version, and cross-reference."""

import json
from pathlib import Path

import pytest

from examen.artifact.loader import (
    ArtifactLoadError,
    SchemaVersionError,
    load_artifact,
)

FIXTURE_SMALL = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def test_load_valid_fixture() -> None:
    artifact = load_artifact(FIXTURE_SMALL)
    assert artifact["quiz_id"] == "fixture-small-01"
    assert artifact["schema_version"] == 1
    assert len(artifact["questions"]) == 5
    assert len(artifact["topics"]) == 3


def test_load_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "nope.json"
    with pytest.raises(ArtifactLoadError, match="not found"):
        load_artifact(missing)


def test_load_corrupt_json(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not valid json")
    with pytest.raises(ArtifactLoadError, match="parse"):
        load_artifact(bad)


def test_load_missing_required_field(tmp_path: Path) -> None:
    bad = tmp_path / "missing.json"
    bad.write_text('{"schema_version": 1, "quiz_id": "x"}')
    with pytest.raises(ArtifactLoadError, match="schema"):
        load_artifact(bad)


def test_load_wrong_schema_version(tmp_path: Path) -> None:
    bad = tmp_path / "v2.json"
    bad.write_text('{"schema_version": 2, "quiz_id": "x"}')
    with pytest.raises(SchemaVersionError, match="schema_version"):
        load_artifact(bad)


def test_load_rejects_orphan_topic_id_in_question(tmp_path: Path) -> None:
    """Cross-reference check: every question.topic_id must match a topics[].id."""
    # Build a minimally-valid artifact then break the cross-ref
    valid = json.loads(FIXTURE_SMALL.read_text())
    valid["questions"][0]["topic_id"] = "does_not_exist"
    bad = tmp_path / "orphan.json"
    bad.write_text(json.dumps(valid))
    with pytest.raises(ArtifactLoadError, match="topic_id"):
        load_artifact(bad)


def test_load_rejects_orphan_topic_id_in_drill(tmp_path: Path) -> None:
    """Same cross-ref check applies to drill_questions keys."""
    valid = json.loads(FIXTURE_SMALL.read_text())
    # Add a drill bucket keyed by an unknown topic
    valid["drill_questions"]["mystery"] = []
    bad = tmp_path / "orphan_drill.json"
    bad.write_text(json.dumps(valid))
    with pytest.raises(ArtifactLoadError, match=r"drill_questions bucket.*unknown topic_id"):
        load_artifact(bad)


def test_load_rejects_predict_output_questions(tmp_path: Path) -> None:
    """The runner cannot render or grade predict_output questions yet."""
    valid = json.loads(FIXTURE_SMALL.read_text())
    valid["questions"][0]["type"] = "predict_output"
    bad = tmp_path / "predict.json"
    bad.write_text(json.dumps(valid))
    with pytest.raises(ArtifactLoadError, match="predict_output"):
        load_artifact(bad)


def test_load_rejects_multiple_choice_without_four_options(tmp_path: Path) -> None:
    valid = json.loads(FIXTURE_SMALL.read_text())
    valid["questions"][0]["answer"]["options"] = valid["questions"][0]["answer"]["options"][:2]
    bad = tmp_path / "short_mc.json"
    bad.write_text(json.dumps(valid))
    with pytest.raises(ArtifactLoadError, match="schema"):
        load_artifact(bad)


def test_load_rejects_multiple_choice_correct_id_not_in_options(tmp_path: Path) -> None:
    valid = json.loads(FIXTURE_SMALL.read_text())
    valid["questions"][0]["answer"]["correct"] = "z"
    bad = tmp_path / "bad_correct.json"
    bad.write_text(json.dumps(valid))
    with pytest.raises(ArtifactLoadError, match="correct"):
        load_artifact(bad)


def test_load_rejects_blast_radius_correct_set_outside_candidates(tmp_path: Path) -> None:
    valid = json.loads(FIXTURE_SMALL.read_text())
    valid["questions"][1]["answer"]["candidates"] = ["visible.py"]
    valid["questions"][1]["answer"]["correct_set"] = ["hidden.py"]
    bad = tmp_path / "impossible_blast.json"
    bad.write_text(json.dumps(valid))

    with pytest.raises(ArtifactLoadError, match="correct_set.*candidates"):
        load_artifact(bad)


def test_load_rejects_duplicate_baseline_question_ids(tmp_path: Path) -> None:
    valid = json.loads(FIXTURE_SMALL.read_text())
    valid["questions"][1]["id"] = valid["questions"][0]["id"]
    bad = tmp_path / "duplicate_baseline_id.json"
    bad.write_text(json.dumps(valid))

    with pytest.raises(ArtifactLoadError, match="duplicate question id"):
        load_artifact(bad)


def test_load_rejects_duplicate_baseline_and_drill_question_ids(tmp_path: Path) -> None:
    valid = json.loads(FIXTURE_SMALL.read_text())
    valid["drill_questions"]["auth"][0]["id"] = valid["questions"][0]["id"]
    bad = tmp_path / "duplicate_drill_id.json"
    bad.write_text(json.dumps(valid))

    with pytest.raises(ArtifactLoadError, match="duplicate question id"):
        load_artifact(bad)


def test_load_rejects_directory_path(tmp_path: Path) -> None:
    """A path that is a directory should fail with ArtifactLoadError, not IsADirectoryError."""
    with pytest.raises(ArtifactLoadError, match="not found or is not a regular file"):
        load_artifact(tmp_path)


def test_load_accepts_str_path() -> None:
    """str paths should be coerced to Path internally."""
    artifact = load_artifact(str(FIXTURE_SMALL))
    assert artifact["quiz_id"] == "fixture-small-01"
