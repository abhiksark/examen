# tests/unit/testtopic_verdict.py
"""Tests for the topic verdict microcopy lookup."""

from __future__ import annotations

import pytest

from examen.viewmodel import topic_verdict


@pytest.mark.parametrize(
    "score, cal, expected_substr",
    [
        (0.85, 0.02, "knew you knew"),
        (0.85, -0.05, "knew you knew"),
        (0.65, -0.25, "more confident than warranted"),
        (0.40, -0.30, "confidently wrong"),
        (0.30, 0.10, "calibrated"),
        (0.70, 0.15, "hesitation"),
        (0.55, 0.00, "Mixed signal"),
    ],
)
def testtopic_verdict_branches(score: float, cal: float, expected_substr: str) -> None:
    out = topic_verdict(score=score, calibration=cal, floor=2)
    assert expected_substr.lower() in out.lower()
