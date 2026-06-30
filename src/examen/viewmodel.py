# src/examen/viewmodel.py
"""Shape domain data for the templates: verdicts, heatmap bins, progress beads.

Pure functions — no HTTP, no database, no filesystem. Everything the results
and question screens display that isn't raw artifact data is computed here.
"""

from __future__ import annotations

from typing import Any

from examen.adaptive.loop import SessionState
from examen.artifact.types import Artifact, Question

CHIP_LABELS = ["no idea", "guessing", "could be wrong", "pretty sure", "certain"]


def topic_verdict(*, score: float, calibration: float, floor: int) -> str:
    """One-line verdict for a topic on the results screen.

    First match wins. Drives the topic-card microcopy. Calibration follows the
    scoring convention (miscalibration_delta = conf_norm - correctness):
    positive = overconfident (confident but wrong), negative = underconfident
    (hesitant but right). The phrasing is deliberately verbatim and slightly
    opinionated — this is the moment the tool earns its name.
    """
    if score >= 0.8 and abs(calibration) <= 0.1:
        return "You knew it, and you knew you knew it. Solid."
    if score < 0.5 and calibration >= 0.2:
        return "You were confidently wrong here. Worth re-reading the recent diff."
    if score < 0.5 and calibration <= 0.0:
        return "Calibrated — you said you weren't sure, and you weren't."
    if score >= 0.6 and calibration >= 0.2:
        return "Got most right, but more confident than warranted."
    if score >= 0.6 and calibration <= -0.2:
        return "Got it right, mostly when you committed. Some hesitation."
    return "Mixed signal. Worth a second pass when you have time."


_GRADE_CAPTION = {
    "A": "You actually know your codebase.",
    "B": "Solid, with a few blind spots.",
    "C": "Shakier than you'd like to admit.",
    "D": "You shipped code you don't fully understand.",
    "F": "Be honest — you had no idea.",
}


def score_to_grade(score: float) -> str:
    """Letter grade for an overall score in [0, 1]. Examen grades hard."""
    if score >= 0.9:
        return "A"
    if score >= 0.8:
        return "B"
    if score >= 0.7:
        return "C"
    if score >= 0.6:
        return "D"
    return "F"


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


def score_bucket(score: float) -> int:
    """Bin score in [0,1] into 0..4."""
    # Treat 1.0 as the top bucket (not its own out-of-range bin).
    if score >= 1.0:
        return 4
    if score < 0.0:
        return 0
    return int(score * 5)


def heatmap_grid(topics: list[dict[str, Any]]) -> dict[str, list[list[dict[str, Any]]]]:
    """Bin topics into a 3x5 grid: (confidence_band, correctness_bucket).

    Topic dicts must carry `avg_confidence` (1–5 float) and `score` (0–1 float).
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
        bucket = score_bucket(float(t["score"]))
        grid[band][bucket].append(t)
    return grid


# Retention review (results screen): classify each answered question into a
# learning quadrant and assemble its per-question correction card.

# Order most-malleable-memory first. confident_correct is absent on purpose —
# reviewing what you already know wastes attention (cognitive load).
_REVIEW_ORDER = ("confident_wrong", "unsure_wrong", "got_lucky")
_REVIEW_TAGS = {
    "confident_wrong": "Sure — and wrong",
    "unsure_wrong": "Wrong",
    "got_lucky": "Lucky guess",
}


def review_quadrant(*, correctness: float, confidence: int) -> str:
    """Classify one answer into a learning quadrant.

    'correct' uses the runner's own 0.5 boundary (serve._grade / on_correct);
    'confident' reuses the heatmap's top band (conf_band == 'very_sure', i.e.
    confidence >= 4) so the review and heatmap agree on who was "sure".
    """
    correct = correctness >= 0.5
    confident = conf_band(float(confidence)) == "very_sure"
    if not correct:
        return "confident_wrong" if confident else "unsure_wrong"
    return "confident_correct" if confident else "got_lucky"


def _answer_feedback(question: Question, correctness: float) -> dict[str, Any]:
    """Type-specific 'here is the right answer' payload for a review card.

    The chosen wrong option is not persisted (no answer-table column for it), so
    feedback shows the correct answer, never a 'you picked X' diff.
    """
    answer = question["answer"]
    if question["type"] == "mc":
        correct_id = answer.get("correct", "")
        correct_text = next(
            (o["text"] for o in answer.get("options", []) if o["id"] == correct_id),
            correct_id,
        )
        return {
            "kind": "mc",
            "correct_text": correct_text,
            "explanation": answer.get("explanation", ""),
        }
    if question["type"] == "blast_radius":
        # no stored pick, so the "diff" is the impacted set + score.
        return {
            "kind": "blast_radius",
            "correct_set": list(answer.get("correct_set", [])),
            "score_pct": round(correctness * 100),
        }
    raise ValueError(f"unsupported question type for review: {question['type']!r}")


def review_items(
    answers: list[dict[str, Any]], artifact: Artifact,
) -> list[dict[str, Any]]:
    """End-of-quiz retention review: one correction card per answered question
    worth revisiting, ordered most-malleable-memory first.

    `answers` is the persisted answer rows as dicts with keys question_id,
    confidence (int 1-5), correctness (float 0-1). confident_correct answers
    are dropped. Stable within a quadrant (input order preserved).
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
            **_answer_feedback(question, float(a["correctness"])),
        })
    items.sort(key=lambda it: _REVIEW_ORDER.index(it["quadrant"]))
    return items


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
