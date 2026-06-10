# src/examen/artifact/types.py
"""Static types mirroring the quiz-artifact JSON Schema (schema.json, v1).

schema.json remains the single runtime contract — load_artifact validates
against it with jsonschema before anything downstream runs. These TypedDicts
are its static shadow: they give the rest of the codebase typed access to
artifact data without a second runtime validator that could drift.

If you change schema.json, change these to match. The golden-fixture test
(tests/unit/test_golden_fixture.py) and the loader tests exercise real
artifacts through typed code paths, which catches most mismatches.
"""

from __future__ import annotations

from typing import Any, Literal, NotRequired, TypedDict


class FileRef(TypedDict):
    path: str
    lines: str


class QuestionContext(TypedDict):
    files: list[FileRef]
    preamble: NotRequired[str]


class MCOption(TypedDict):
    id: str
    text: str


class Answer(TypedDict):
    """Answer payload; shape depends on the question type.

    mc           → options + correct (+ optional explanation)
    blast_radius → candidates + correct_set + scoring
    A single TypedDict with NotRequired fields models the union faithfully
    enough for grading and templating; question["type"] is the discriminator.
    """

    options: NotRequired[list[MCOption]]
    correct: NotRequired[str]
    explanation: NotRequired[str]
    candidates: NotRequired[list[str]]
    correct_set: NotRequired[list[str]]
    scoring: NotRequired[Literal["jaccard", "exact"]]


class Verification(TypedDict):
    source: Literal["codegraph", "llm_projected"]
    queries: NotRequired[list[Any]]


class Question(TypedDict):
    id: str
    topic_id: str
    type: Literal["mc", "blast_radius", "predict_output"]
    difficulty: int
    weight: float
    is_drill: bool
    context: QuestionContext
    prompt: str
    answer: Answer
    verification: Verification


class Topic(TypedDict):
    id: str
    label: str
    files: list[str]
    leiden_community_id: NotRequired[int | None]


class Repo(TypedDict):
    root: str
    commit: str
    branch: NotRequired[str | None]
    dirty: bool


class Mode(TypedDict):
    kind: Literal["diff", "path", "repo"]
    params: dict[str, Any]


class Generator(TypedDict):
    model: str
    codegraph_version: str
    skill_version: str


class Artifact(TypedDict):
    schema_version: int
    quiz_id: str
    generated_at: str
    generator: Generator
    repo: Repo
    mode: Mode
    topics: list[Topic]
    questions: list[Question]
    drill_questions: dict[str, list[Question]]
