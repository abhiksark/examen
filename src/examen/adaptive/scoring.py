# src/examen/adaptive/scoring.py
"""Brier-style scoring, calibration math, and Jaccard similarity.

Pure functions, no side effects, no dependencies beyond stdlib.
"""

from __future__ import annotations


def confidence_to_norm(confidence: int) -> float:
    """Map confidence rating (1..5) to normalized probability in [0, 1]."""
    if confidence not in {1, 2, 3, 4, 5}:
        raise ValueError(f"confidence must be in {{1,2,3,4,5}}, got {confidence}")
    return (confidence - 1) / 4


def brier_score(*, correctness: float, confidence: int) -> float:
    """Unweighted Brier-style score: 1 - (correctness - conf_norm)^2.

    correctness must be in [0, 1].
    """
    if not 0.0 <= correctness <= 1.0:
        raise ValueError(f"correctness must be in [0,1], got {correctness}")
    conf_norm = confidence_to_norm(confidence)
    return 1.0 - (correctness - conf_norm) ** 2


def miscalibration_delta(*, correctness: float, confidence: int) -> float:
    """Signed miscalibration. Positive = overconfident; negative = underconfident."""
    return confidence_to_norm(confidence) - correctness


def contribution(*, correctness: float, confidence: int, weight: float) -> float:
    """Weighted contribution of a single answer to aggregate scores."""
    if weight <= 0:
        raise ValueError(f"weight must be > 0, got {weight}")
    return weight * brier_score(correctness=correctness, confidence=confidence)


def jaccard_similarity(a: set[str], b: set[str]) -> float:
    """Jaccard similarity |A ∩ B| / |A ∪ B|.

    Convention: empty/empty -> 1.0 (the user correctly selected "nothing").
    """
    if not a and not b:
        return 1.0
    union = a | b
    if not union:
        return 0.0  # unreachable given above check, defensive
    return len(a & b) / len(union)
