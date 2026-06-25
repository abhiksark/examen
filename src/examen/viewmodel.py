# src/examen/viewmodel.py
"""Shape domain data for the templates: verdicts, heatmap bins, progress beads.

Pure functions — no HTTP, no database, no filesystem. Everything the results
and question screens display that isn't raw artifact data is computed here.
"""

from __future__ import annotations

from typing import Any

from examen.adaptive.loop import SessionState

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
