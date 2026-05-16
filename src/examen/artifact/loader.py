# src/examen/artifact/loader.py
"""Load and validate quiz artifacts against the JSON Schema."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path
from typing import Any

import jsonschema

SUPPORTED_SCHEMA_VERSION = 1


class ArtifactLoadError(Exception):
    """Raised when an artifact cannot be loaded or fails schema validation."""


class SchemaVersionError(ArtifactLoadError):
    """Raised when the artifact's schema_version is unsupported."""


def _load_schema() -> dict[str, Any]:
    schema_text = resources.files("examen.artifact").joinpath("schema.json").read_text()
    return json.loads(schema_text)


def _check_topic_cross_refs(data: dict[str, Any]) -> None:
    """Verify question.topic_id and drill_questions keys reference known topics."""
    known_topic_ids = {t["id"] for t in data.get("topics", [])}
    for q in data.get("questions", []):
        if q.get("topic_id") not in known_topic_ids:
            raise ArtifactLoadError(
                f"question {q.get('id')!r} references unknown topic_id "
                f"{q.get('topic_id')!r}; known topics: {sorted(known_topic_ids)}"
            )
    for drill_topic_id, qs in (data.get("drill_questions") or {}).items():
        if drill_topic_id not in known_topic_ids:
            raise ArtifactLoadError(
                f"drill_questions bucket {drill_topic_id!r} references unknown "
                f"topic_id; known topics: {sorted(known_topic_ids)}"
            )
        for q in qs:
            if q.get("topic_id") not in known_topic_ids:
                raise ArtifactLoadError(
                    f"drill question {q.get('id')!r} references unknown topic_id "
                    f"{q.get('topic_id')!r}"
                )


def load_artifact(path: Path) -> dict[str, Any]:
    """Load and validate a quiz artifact from disk.

    Raises:
        ArtifactLoadError: missing file, parse error, schema violation, or
            cross-reference failure (e.g. a question whose topic_id does not
            match any topics[].id).
        SchemaVersionError: schema_version is unsupported.
    """
    if not path.exists():
        raise ArtifactLoadError(f"Artifact file not found: {path}")

    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ArtifactLoadError(f"Failed to parse JSON at {path}: {e}") from e

    version = data.get("schema_version")
    if version != SUPPORTED_SCHEMA_VERSION:
        raise SchemaVersionError(
            f"Unsupported schema_version={version!r} in {path}. "
            f"This runner supports schema_version={SUPPORTED_SCHEMA_VERSION}. "
            f"Upgrade examen: pip install -U examen"
        )

    schema = _load_schema()
    try:
        jsonschema.validate(instance=data, schema=schema)
    except jsonschema.ValidationError as e:
        raise ArtifactLoadError(
            f"Artifact fails schema validation at {path}: {e.message}"
        ) from e

    _check_topic_cross_refs(data)
    return data
