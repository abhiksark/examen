# src/examen/viewmodel.py
"""Shape domain data for the templates: verdicts, heatmap bins, progress beads.

Pure functions — no HTTP, no database, no filesystem. Everything the results
and question screens display that isn't raw artifact data is computed here.
"""

from __future__ import annotations

import math
from typing import Any

from examen.adaptive.loop import SessionState
from examen.artifact.types import Artifact, Question
from examen.results import SessionResult

CHIP_LABELS = ["no idea", "guessing", "could be wrong", "pretty sure", "certain"]


def topic_verdict(*, accuracy: float, calibration_bias: float, floor: int) -> str:
    """One-line verdict for a topic on the results screen.

    First match wins. Drives the topic-card microcopy. Calibration follows the
    scoring convention (miscalibration_delta = conf_norm - correctness):
    positive = overconfident (confident but wrong), negative = underconfident
    (hesitant but right). ``accuracy`` is raw weighted correctness, not the
    Brier-style calibration-quality score stored separately in history. The
    phrasing is deliberately verbatim and slightly opinionated — this is the
    moment the tool earns its name.
    """
    del floor  # Reserved for future floor-aware wording.
    if accuracy >= 0.8 and abs(calibration_bias) <= 0.1:
        return "You knew it, and you knew you knew it. Solid."
    if accuracy < 0.5 and calibration_bias >= 0.2:
        return "You were confidently wrong here. Worth re-reading the recent diff."
    if accuracy < 0.5 and calibration_bias <= 0.0:
        return "Calibrated — you said you weren't sure, and you weren't."
    if accuracy >= 0.6 and calibration_bias >= 0.2:
        return "Got most right, but more confident than warranted."
    if accuracy >= 0.6 and calibration_bias <= -0.2:
        return "Got it right, mostly when you committed. Some hesitation."
    return "Mixed signal. Worth a second pass when you have time."


_GRADE_CAPTION = {
    "A": "You actually know your codebase.",
    "B": "Solid, with a few blind spots.",
    "C": "Shakier than you'd like to admit.",
    "D": "You shipped code you don't fully understand.",
    "F": "Be honest — you had no idea.",
}


def accuracy_to_grade(accuracy: float) -> str:
    """Letter grade for weighted correctness in [0, 1]. Examen grades hard."""
    if accuracy >= 0.9:
        return "A"
    if accuracy >= 0.8:
        return "B"
    if accuracy >= 0.7:
        return "C"
    if accuracy >= 0.6:
        return "D"
    return "F"


def score_to_grade(score: float) -> str:
    """Backward-compatible alias for :func:`accuracy_to_grade`."""
    return accuracy_to_grade(score)


def grade_caption(grade: str) -> str:
    """One-line caption for a letter grade, in the tool's voice."""
    return _GRADE_CAPTION.get(grade, "")


def strip_path(label: str) -> str:
    """Reduce a possibly path-like topic label to its leaf, so a shared card
    never leaks a repo's directory structure."""
    return label.rstrip("/").split("/")[-1] or label


def conf_band(avg_conf: float) -> str:
    """Bin average confidence (1-5) into the heatmap's three Y-axis bands."""
    if avg_conf >= 3.5:
        return "very_sure"
    if avg_conf >= 2.5:
        return "somewhat"
    return "unsure"


def accuracy_bucket(accuracy: float) -> int:
    """Bin accuracy in [0,1] into 0..4."""
    # Treat 1.0 as the top bucket (not its own out-of-range bin).
    if accuracy >= 1.0:
        return 4
    if accuracy < 0.0:
        return 0
    return int(accuracy * 5)


def score_bucket(score: float) -> int:
    """Backward-compatible alias for :func:`accuracy_bucket`."""
    return accuracy_bucket(score)


def heatmap_grid(topics: list[dict[str, Any]]) -> dict[str, list[list[dict[str, Any]]]]:
    """Bin topics into a 3x5 grid: (confidence_band, correctness_bucket).

    Topic dicts must carry `avg_confidence` (1–5 float) and `accuracy` (0–1 float).
    Returns an ordered dict keyed by confidence band (very_sure, somewhat,
    unsure), each value a 5-element list of topic lists.
    """
    grid: dict[str, list[list[dict[str, Any]]]] = {
        "very_sure": [[] for _ in range(5)],
        "somewhat": [[] for _ in range(5)],
        "unsure": [[] for _ in range(5)],
    }
    for t in topics:
        band = conf_band(float(t["avg_confidence"]))
        bucket = accuracy_bucket(float(t["accuracy"]))
        grid[band][bucket].append(t)
    return grid


# Retention review (results screen): classify each answered question into a
# learning quadrant and assemble its per-question correction card.

# Order most-malleable-memory first. confident_correct is absent on purpose —
# reviewing what you already know wastes attention (cognitive load).
_REVIEW_ORDER = ("confident_wrong", "partial", "unsure_wrong", "got_lucky")
_REVIEW_TAGS = {
    "confident_wrong": "Sure — and wrong",
    "partial": "Partially right",
    "unsure_wrong": "Wrong",
    "got_lucky": "Lucky guess",
}


def review_quadrant(*, correctness: float, confidence: int) -> str:
    """Classify one answer into a learning quadrant.

    Only exact 1.0 correctness is fully correct for review purposes. Partial
    Jaccard credit remains actionable even when the adaptive loop treats a
    score at or above 0.5 as a successful transition. ``confident`` reuses the
    heatmap's top band (confidence >= 4).
    """
    fully_correct = math.isclose(correctness, 1.0, abs_tol=1e-12)
    confident = conf_band(float(confidence)) == "very_sure"
    if not fully_correct and correctness > 0.0:
        return "partial"
    if not fully_correct:
        return "confident_wrong" if confident else "unsure_wrong"
    return "confident_correct" if confident else "got_lucky"


def _answer_feedback(
    question: Question,
    correctness: float,
    selected_choices: list[str] | None,
) -> dict[str, Any]:
    """Type-specific 'here is the right answer' payload for a review card.

    ``selected_choices`` is ``None`` for legacy history rows created before
    answer selections were persisted.
    """
    answer = question["answer"]
    if question["type"] == "mc":
        correct_id = answer.get("correct", "")
        correct_text = next(
            (o["text"] for o in answer.get("options", []) if o["id"] == correct_id),
            correct_id,
        )
        option_text = {o["id"]: o["text"] for o in answer.get("options", [])}
        return {
            "kind": "mc",
            "correct_text": correct_text,
            "explanation": answer.get("explanation", ""),
            "selected_texts": (
                [option_text.get(choice, choice) for choice in selected_choices]
                if selected_choices is not None
                else None
            ),
        }
    if question["type"] == "blast_radius":
        correct_set = set(answer.get("correct_set", []))
        selected_set = set(selected_choices or [])
        has_selections = selected_choices is not None
        return {
            "kind": "blast_radius",
            "correct_set": sorted(correct_set),
            "selected_set": sorted(selected_set) if has_selections else None,
            "missed_set": sorted(correct_set - selected_set) if has_selections else None,
            "extra_set": sorted(selected_set - correct_set) if has_selections else None,
            "score_pct": round(correctness * 100),
        }
    raise ValueError(f"unsupported question type for review: {question['type']!r}")


def review_items(
    answers: list[dict[str, Any]], artifact: Artifact,
) -> list[dict[str, Any]]:
    """End-of-quiz retention review: one correction card per answered question
    worth revisiting, ordered most-malleable-memory first.

    `answers` is the persisted answer rows as dicts with keys question_id,
    confidence (int 1-5), correctness (float 0-1), and selected_choices
    (list[str] or None for legacy rows). Only fully correct, high-confidence
    answers are dropped. Stable within a quadrant (input order preserved).
    """
    by_id: dict[str, Question] = {q["id"]: q for q in artifact["questions"]}
    for drills in artifact["drill_questions"].values():
        for q in drills:
            by_id[q["id"]] = q
    labels = {t["id"]: t["label"] for t in artifact["topics"]}

    items: list[dict[str, Any]] = []
    for a in answers:
        question = by_id.get(a["question_id"])
        if question is None:  # artifact changed under a replayed session
            continue
        quadrant = review_quadrant(
            correctness=float(a["correctness"]), confidence=int(a["confidence"]),
        )
        if quadrant == "confident_correct":
            continue
        items.append({
            "quadrant": quadrant,
            "tag": _REVIEW_TAGS[quadrant],
            "topic": labels.get(question["topic_id"], question["topic_id"]),
            "prompt": question["prompt"],
            "files": question["context"]["files"],
            "confidence": int(a["confidence"]),
            **_answer_feedback(
                question,
                float(a["correctness"]),
                a.get("selected_choices"),
            ),
        })
    items.sort(key=lambda it: _REVIEW_ORDER.index(it["quadrant"]))
    return items


def early_finish_message(
    *,
    questions_shown: int,
    baseline_budget: int,
) -> str | None:
    """Copy when adaptive ends before the full baseline budget is spent."""
    if baseline_budget <= 0 or questions_shown >= baseline_budget:
        return None
    if questions_shown <= 0:
        return None
    return (
        f"Finished early after {questions_shown} of up to {baseline_budget} "
        "questions — every topic reached a difficulty floor. "
        "That is normal for the adaptive loop, not a crash."
    )


def build_results_view(
    result: SessionResult,
    *,
    baseline_budget: int | None = None,
    staleness: list[str] | None = None,
) -> dict[str, Any]:
    """Shape one completed session for the full results template."""
    topics: list[dict[str, Any]] = []
    for topic in result.topics:
        label = topic.label
        accuracy = topic.accuracy
        average_confidence = topic.average_confidence
        topics.append({
            "id": topic.topic_id,
            "label": label,
            "accuracy": accuracy,
            "calibration_score": topic.calibration_score,
            "calibration_bias": topic.calibration_bias,
            "floor": topic.floor_difficulty,
            "avg_confidence": average_confidence,
            "abbr": (
                label.split("/")[-1][:4] if "/" in label else label[:4]
            ).strip(),
            "verdict": topic_verdict(
                accuracy=accuracy,
                calibration_bias=topic.calibration_bias,
                floor=int(topic.floor_difficulty or 0),
            ),
            "warn": average_confidence >= 3.5 and accuracy < 0.4,
        })

    review: list[dict[str, Any]] = []
    if result.artifact is not None:
        review = review_items(
            [
                {
                    "question_id": answer.question_id,
                    "confidence": answer.confidence,
                    "correctness": answer.correctness,
                    "selected_choices": answer.selected_choices,
                }
                for answer in result.answers
            ],
            result.artifact,
        )

    budget = baseline_budget
    if budget is None and result.artifact is not None:
        budget = len(result.artifact["questions"])
    early = (
        early_finish_message(
            questions_shown=result.questions_shown,
            baseline_budget=budget,
        )
        if budget is not None
        else None
    )

    return {
        "qshown": result.questions_shown,
        "overall_accuracy": result.accuracy,
        "overall_calibration_score": result.calibration_score,
        "overall_bias": result.calibration_bias,
        "topics": sorted(topics, key=lambda topic: topic["accuracy"]),
        "heatmap": heatmap_grid(topics),
        "review": review,
        "review_error": result.artifact_error,
        "repo_path": result.repo_path,
        "early_finish_message": early,
        "staleness_messages": list(staleness or []),
    }


def build_card_view(result: SessionResult) -> dict[str, Any]:
    """Shape one completed session for the path-free share card."""
    grade = accuracy_to_grade(result.accuracy)
    return {
        "grade": grade,
        "caption": grade_caption(grade),
        "accuracy_pct": round(result.accuracy * 100),
        "calibration_score": result.calibration_score,
        "calibration_bias": result.calibration_bias,
        "qshown": result.questions_shown,
        "topics": [
            {
                "label": strip_path(topic.label),
                "pct": round(topic.accuracy * 100),
            }
            for topic in sorted(result.topics, key=lambda topic: topic.accuracy)
        ],
    }


def build_beads(state: SessionState, qnum: int) -> list[dict[str, str]]:
    """Progress beads for the question screen's bead row."""
    total = max(qnum, state.questions_answered + state.budget_remaining)
    out: list[dict[str, str]] = []
    for i in range(1, total + 1):
        if i < qnum:
            st = "past"
        elif i == qnum:
            st = "current"
        else:
            st = "future"
        out.append({"state": st, "kind": "baseline"})
    return out
