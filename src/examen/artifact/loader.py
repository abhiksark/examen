# src/examen/artifact/loader.py
"""Load and validate quiz artifacts against the JSON Schema."""

from __future__ import annotations

import json
import math
from importlib import resources
from pathlib import Path
from typing import Any, Never, cast

import jsonschema

from examen.artifact.types import Artifact

SUPPORTED_SCHEMA_VERSION = 1
_FORMAT_CHECKER = jsonschema.FormatChecker()


class ArtifactLoadError(Exception):
    """Raised when an artifact cannot be loaded or fails schema validation."""


class SchemaVersionError(ArtifactLoadError):
    """Raised when the artifact's schema_version is unsupported."""


def _load_schema() -> dict[str, Any]:
    schema_text = (
        resources.files("examen.artifact").joinpath("schema.json").read_text(encoding="utf-8")
    )
    return cast(dict[str, Any], json.loads(schema_text))


def _check_topic_cross_refs(data: dict[str, Any]) -> None:
    """Verify question.topic_id and drill_questions keys reference known topics.

    Precondition: data has already passed jsonschema validation, so
    'topics', 'questions', and 'drill_questions' are guaranteed present.
    """
    topic_ids = [topic["id"] for topic in data["topics"]]
    known_topic_ids = set(topic_ids)
    if len(known_topic_ids) != len(topic_ids):
        raise ArtifactLoadError("duplicate topic id")
    for q in data["questions"]:
        if q["topic_id"] not in known_topic_ids:
            raise ArtifactLoadError(
                f"question {q['id']!r} references unknown topic_id "
                f"{q['topic_id']!r}; known topics: {sorted(known_topic_ids)}"
            )
    for drill_topic_id, qs in data["drill_questions"].items():
        if drill_topic_id not in known_topic_ids:
            raise ArtifactLoadError(
                f"drill_questions bucket {drill_topic_id!r} references unknown "
                f"topic_id; known topics: {sorted(known_topic_ids)}"
            )
        for q in qs:
            if q["topic_id"] not in known_topic_ids:
                raise ArtifactLoadError(
                    f"drill question {q['id']!r} references unknown topic_id "
                    f"{q['topic_id']!r}"
                )
            if q["topic_id"] != drill_topic_id:
                raise ArtifactLoadError(
                    f"drill question {q['id']!r} has topic_id {q['topic_id']!r}, "
                    f"but is stored in drill_questions[{drill_topic_id!r}]"
                )


def _check_question_semantics(data: dict[str, Any]) -> None:
    """Verify invariants that JSON Schema cannot express cleanly."""
    questions = list(data["questions"])
    for question in questions:
        if question["is_drill"]:
            raise ArtifactLoadError(
                f"baseline question {question['id']!r} must set is_drill=false"
            )
    for drill_questions in data["drill_questions"].values():
        for question in drill_questions:
            if not question["is_drill"]:
                raise ArtifactLoadError(
                    f"drill question {question['id']!r} must set is_drill=true"
                )
        questions.extend(drill_questions)

    seen_question_ids: set[str] = set()
    for q in questions:
        try:
            finite_weight = math.isfinite(float(q.get("weight", 1.0)))
        except (OverflowError, TypeError, ValueError):
            finite_weight = False
        if not finite_weight:
            raise ArtifactLoadError(
                f"question {q['id']!r} weight must be a finite number"
            )
        qid = q["id"]
        if qid in seen_question_ids:
            raise ArtifactLoadError(f"duplicate question id {qid!r}")
        seen_question_ids.add(qid)

        if q["type"] == "mc":
            options = q["answer"]["options"]
            option_ids = [opt["id"] for opt in options]
            if sorted(option_ids) != ["a", "b", "c", "d"]:
                raise ArtifactLoadError(
                    f"multiple-choice question {q['id']!r} must use option ids "
                    "'a', 'b', 'c', and 'd'"
                )
            correct = q["answer"]["correct"]
            if correct not in option_ids:
                raise ArtifactLoadError(
                    f"multiple-choice question {q['id']!r} has correct={correct!r}, "
                    f"but option ids are {option_ids!r}"
                )
        elif q["type"] == "blast_radius":
            candidates = set(q["answer"]["candidates"])
            correct_set = set(q["answer"]["correct_set"])
            missing = sorted(correct_set - candidates)
            if missing:
                raise ArtifactLoadError(
                    f"blast-radius question {q['id']!r} has correct_set entries "
                    f"not present in candidates: {missing!r}"
                )


def _validate_artifact_data(data: dict[str, Any], *, source: str) -> Artifact:
    """Validate decoded artifact data and return its typed representation."""
    version = data.get("schema_version")
    if version != SUPPORTED_SCHEMA_VERSION:
        raise SchemaVersionError(
            f"Unsupported schema_version={version!r} in {source}. "
            f"This runner supports schema_version={SUPPORTED_SCHEMA_VERSION}. "
            f"Upgrade examen: pip install -U examen"
        )

    schema = _load_schema()
    try:
        jsonschema.validate(
            instance=data,
            schema=schema,
            format_checker=_FORMAT_CHECKER,
        )
    except jsonschema.ValidationError as e:
        raise ArtifactLoadError(
            f"Artifact fails schema validation at {source}: {e.message}"
        ) from e

    _check_topic_cross_refs(data)
    _check_question_semantics(data)
    # Safe: the artifact just passed jsonschema validation against the
    # contract these TypedDicts mirror.
    return cast(Artifact, data)


def parse_artifact(raw: str, *, source: str = "<memory>") -> Artifact:
    """Parse and validate an artifact JSON snapshot held in memory.

    Args:
        raw: JSON text containing a quiz artifact.
        source: Human-readable label included in validation errors.

    Raises:
        ArtifactLoadError: malformed JSON, schema violation, cross-reference
            failure, or semantic failure.
        SchemaVersionError: schema_version is unsupported.
    """
    def reject_non_finite(value: str) -> Never:
        raise ValueError(f"non-finite number {value!r} is not valid artifact JSON")

    def parse_finite_float(value: str) -> float:
        parsed = float(value)
        if not math.isfinite(parsed):
            reject_non_finite(value)
        return parsed

    try:
        decoded = json.loads(
            raw,
            parse_constant=reject_non_finite,
            parse_float=parse_finite_float,
        )
    except ValueError as e:
        raise ArtifactLoadError(f"Failed to parse JSON at {source}: {e}") from e

    if not isinstance(decoded, dict):
        raise ArtifactLoadError(
            f"Artifact fails schema validation at {source}: expected a JSON object"
        )
    return _validate_artifact_data(cast(dict[str, Any], decoded), source=source)


def load_artifact(path: Path | str) -> Artifact:
    """Load and validate a quiz artifact from disk.

    Raises:
        ArtifactLoadError: missing file, parse error, schema violation, or
            cross-reference failure (e.g. a question whose topic_id does not
            match any topics[].id).
        SchemaVersionError: schema_version is unsupported.
    """
    path = Path(path)  # accept str or Path; normalize to Path
    if not path.is_file():
        raise ArtifactLoadError(f"Artifact file not found or is not a regular file: {path}")

    raw = path.read_text(encoding="utf-8")
    return parse_artifact(raw, source=str(path))
