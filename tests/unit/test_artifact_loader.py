# tests/unit/test_artifact_loader.py
"""Tests for artifact loader: schema validation, version, and cross-reference."""

import json
from pathlib import Path

import pytest

from examen.artifact.loader import (
    ArtifactLoadError,
    SchemaVersionError,
    load_artifact,
    parse_artifact,
)

FIXTURE_SMALL = Path(__file__).parent.parent / "fixtures" / "example_quiz_small.json"


def test_load_valid_fixture() -> None:
    artifact = load_artifact(FIXTURE_SMALL)
    assert artifact["quiz_id"] == "fixture-small-01"
    assert artifact["schema_version"] == 1
    assert len(artifact["questions"]) == 5
    assert len(artifact["topics"]) == 3


def test_parse_valid_artifact_json() -> None:
    artifact = parse_artifact(FIXTURE_SMALL.read_text(), source="persisted session s1")

    assert artifact["quiz_id"] == "fixture-small-01"
    assert artifact["schema_version"] == 1


def test_parse_rejects_invalid_generated_at_format() -> None:
    artifact = json.loads(FIXTURE_SMALL.read_text(encoding="utf-8"))
    artifact["generated_at"] = "not-a-date"

    with pytest.raises(ArtifactLoadError, match=r"not-a-date.*date-time"):
        parse_artifact(json.dumps(artifact), source="invalid timestamp")


def test_parse_rejects_malformed_json() -> None:
    with pytest.raises(
        ArtifactLoadError,
        match=r"Failed to parse JSON at persisted session s1",
    ):
        parse_artifact("{not valid json", source="persisted session s1")


def test_parse_rejects_semantically_invalid_artifact() -> None:
    invalid = json.loads(FIXTURE_SMALL.read_text())
    invalid["questions"][1]["id"] = invalid["questions"][0]["id"]

    with pytest.raises(ArtifactLoadError, match="duplicate question id"):
        parse_artifact(json.dumps(invalid), source="persisted session s1")


@pytest.mark.parametrize("raw_weight", ["NaN", "Infinity", "-Infinity"])
def test_parse_rejects_non_standard_non_finite_numbers(raw_weight: str) -> None:
    raw = FIXTURE_SMALL.read_text().replace(
        '"weight": 1.0,',
        f'"weight": {raw_weight},',
        1,
    )

    with pytest.raises(ArtifactLoadError, match="non-finite number"):
        parse_artifact(raw)


def test_parse_rejects_overflowed_number_anywhere_in_artifact() -> None:
    raw = FIXTURE_SMALL.read_text().replace(
        '"since_commits": 3',
        '"since_commits": 1e400',
        1,
    )

    with pytest.raises(ArtifactLoadError, match="non-finite number"):
        parse_artifact(raw)


@pytest.mark.parametrize("weight", [2.500001, 10**400])
def test_load_rejects_weight_above_contract_maximum(
    tmp_path: Path,
    weight: float | int,
) -> None:
    artifact = json.loads(FIXTURE_SMALL.read_text())
    artifact["questions"][0]["weight"] = weight
    invalid = tmp_path / "invalid_weight.json"
    invalid.write_text(json.dumps(artifact))

    with pytest.raises(ArtifactLoadError, match="schema validation"):
        load_artifact(invalid)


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

    with pytest.raises(ArtifactLoadError, match=r"correct_set.*candidates"):
        load_artifact(bad)


@pytest.mark.parametrize("field", ["candidates", "correct_set"])
def test_load_rejects_empty_blast_radius_answer_sets(
    tmp_path: Path,
    field: str,
) -> None:
    valid = json.loads(FIXTURE_SMALL.read_text())
    valid["questions"][1]["answer"][field] = []
    bad = tmp_path / f"empty_{field}.json"
    bad.write_text(json.dumps(valid))

    with pytest.raises(ArtifactLoadError, match="schema"):
        load_artifact(bad)


@pytest.mark.parametrize("field", ["candidates", "correct_set"])
def test_load_rejects_duplicate_blast_radius_answer_entries(
    tmp_path: Path,
    field: str,
) -> None:
    valid = json.loads(FIXTURE_SMALL.read_text())
    entries = valid["questions"][1]["answer"][field]
    entries.append(entries[0])
    bad = tmp_path / f"duplicate_{field}.json"
    bad.write_text(json.dumps(valid))

    with pytest.raises(ArtifactLoadError, match="schema"):
        load_artifact(bad)


def test_load_rejects_duplicate_topic_ids(tmp_path: Path) -> None:
    valid = json.loads(FIXTURE_SMALL.read_text())
    valid["topics"][1]["id"] = valid["topics"][0]["id"]
    bad = tmp_path / "duplicate_topic_id.json"
    bad.write_text(json.dumps(valid))

    with pytest.raises(ArtifactLoadError, match="duplicate topic id"):
        load_artifact(bad)


def test_load_rejects_drill_question_in_wrong_topic_bucket(tmp_path: Path) -> None:
    valid = json.loads(FIXTURE_SMALL.read_text())
    valid["drill_questions"]["auth"][0]["topic_id"] = "billing"
    bad = tmp_path / "wrong_drill_bucket.json"
    bad.write_text(json.dumps(valid))

    with pytest.raises(ArtifactLoadError, match="stored in drill_questions"):
        load_artifact(bad)


@pytest.mark.parametrize("location", ["baseline", "drill"])
def test_load_rejects_is_drill_flag_that_disagrees_with_placement(
    tmp_path: Path,
    location: str,
) -> None:
    valid = json.loads(FIXTURE_SMALL.read_text())
    if location == "baseline":
        valid["questions"][0]["is_drill"] = True
    else:
        valid["drill_questions"]["auth"][0]["is_drill"] = False
    bad = tmp_path / f"wrong_is_drill_{location}.json"
    bad.write_text(json.dumps(valid))

    with pytest.raises(ArtifactLoadError, match="must set is_drill"):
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
