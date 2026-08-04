# tests/unit/test_scoring.py
"""Tests for Brier-style scoring and calibration math."""

import math

import pytest

from examen.adaptive.scoring import (
    brier_score,
    confidence_to_norm,
    contribution,
    jaccard_similarity,
    miscalibration_delta,
)


def test_confidence_to_norm_endpoints() -> None:
    assert confidence_to_norm(1) == 0.0
    assert confidence_to_norm(5) == 1.0
    assert confidence_to_norm(3) == 0.5


def test_confidence_invalid() -> None:
    with pytest.raises(ValueError):
        confidence_to_norm(0)
    with pytest.raises(ValueError):
        confidence_to_norm(6)


def test_brier_confident_correct() -> None:
    # confidence 5 (norm 1.0), correctness 1.0 -> perfect
    assert brier_score(correctness=1.0, confidence=5) == 1.0


def test_brier_confident_wrong() -> None:
    # confidence 5 (norm 1.0), correctness 0.0 -> punishing
    assert brier_score(correctness=0.0, confidence=5) == 0.0


def test_brier_uncertain_correct() -> None:
    # confidence 1 (norm 0.0), correctness 1.0 -> zero calibration quality
    # 1 - (1 - 0)^2 = 0
    assert brier_score(correctness=1.0, confidence=1) == 0.0


def test_brier_uncertain_wrong() -> None:
    # confidence 1 (norm 0.0), correctness 0.0 -> perfect calibration
    # 1 - (0 - 0)^2 = 1.0
    assert brier_score(correctness=0.0, confidence=1) == 1.0


def test_brier_mid_correct() -> None:
    # confidence 3 (norm 0.5), correctness 1.0
    # 1 - (1 - 0.5)^2 = 0.75
    assert brier_score(correctness=1.0, confidence=3) == 0.75


def test_brier_partial_correctness() -> None:
    # confidence 4 (norm 0.75), correctness 0.5
    # 1 - (0.5 - 0.75)^2 = 1 - 0.0625 = 0.9375
    assert math.isclose(brier_score(correctness=0.5, confidence=4), 0.9375)


def test_miscalibration_overconfident() -> None:
    # confident (norm 1.0), wrong (0.0) -> +1.0
    assert miscalibration_delta(correctness=0.0, confidence=5) == 1.0


def test_miscalibration_underconfident() -> None:
    # uncertain (norm 0.0), correct (1.0) -> -1.0
    assert miscalibration_delta(correctness=1.0, confidence=1) == -1.0


def test_miscalibration_well_calibrated() -> None:
    # mid confidence (0.5), half correct (0.5) -> 0
    assert miscalibration_delta(correctness=0.5, confidence=3) == 0.0


def test_contribution_weights() -> None:
    # weight 1.0 -> contribution == brier
    assert contribution(correctness=1.0, confidence=5, weight=1.0) == 1.0
    # weight 0.5 -> half the brier
    assert contribution(correctness=1.0, confidence=5, weight=0.5) == 0.5


def test_contribution_invalid_weight() -> None:
    with pytest.raises(ValueError):
        contribution(correctness=1.0, confidence=5, weight=0.0)
    with pytest.raises(ValueError):
        contribution(correctness=1.0, confidence=5, weight=-0.1)


def test_brier_invalid_correctness() -> None:
    with pytest.raises(ValueError):
        brier_score(correctness=-0.1, confidence=3)
    with pytest.raises(ValueError):
        brier_score(correctness=1.1, confidence=3)


def test_jaccard_identical() -> None:
    assert jaccard_similarity({"a", "b"}, {"a", "b"}) == 1.0


def test_jaccard_disjoint() -> None:
    assert jaccard_similarity({"a"}, {"b"}) == 0.0


def test_jaccard_partial() -> None:
    assert jaccard_similarity({"a", "b", "c"}, {"b", "c", "d"}) == 0.5


def test_jaccard_both_empty() -> None:
    # Convention: empty/empty -> 1.0 (both selected "no files")
    assert jaccard_similarity(set(), set()) == 1.0


def test_jaccard_one_empty() -> None:
    # One empty, one not -> 0.0
    assert jaccard_similarity(set(), {"a"}) == 0.0
