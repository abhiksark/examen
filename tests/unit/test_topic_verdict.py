# tests/unit/test_topic_verdict.py
"""Tests for the topic verdict microcopy lookup.

Calibration sign convention (miscalibration_delta = conf_norm - correctness):
positive = overconfident (confident but wrong), negative = underconfident.
"""

from __future__ import annotations

import pytest

from examen.viewmodel import topic_verdict


@pytest.mark.parametrize(
    "accuracy, bias, expected_substr",
    [
        (0.85, 0.02, "knew you knew"),                   # high score, calibrated
        (0.85, -0.05, "knew you knew"),                  # high score, near-calibrated
        (0.65, 0.25, "more confident than warranted"),   # decent score, overconfident
        (0.40, 0.30, "confidently wrong"),               # low score, overconfident: danger
        (0.30, -0.10, "calibrated"),                     # low score, appropriately unsure
        (0.70, -0.25, "hesitation"),                     # decent score, underconfident
        (0.55, 0.00, "Mixed signal"),                    # in-between
    ],
)
def test_topic_verdict_branches(
    accuracy: float, bias: float, expected_substr: str,
) -> None:
    out = topic_verdict(accuracy=accuracy, calibration_bias=bias, floor=2)
    assert expected_substr.lower() in out.lower()
