# tests/unit/test_heatmap_grid.py
"""Tests for the 3x5 heatmap bin function."""

from __future__ import annotations

from examen.viewmodel import heatmap_grid


def _topic(label: str, conf: float, accuracy: float, cal: float) -> dict[str, object]:
    return {
        "id": label.replace("/", "_"),
        "label": label,
        "avg_confidence": conf,
        "accuracy": accuracy,
        "calibration_score": 1.0,
        "calibration_bias": cal,
    }


def test_grid_shape() -> None:
    grid = heatmap_grid([])
    # 3 confidence bands × 5 correctness bands
    assert list(grid.keys()) == ["very_sure", "somewhat", "unsure"]
    assert all(len(row) == 5 for row in grid.values())


def test_high_conf_correct_lands_top_right() -> None:
    t = _topic("auth", conf=4.5, accuracy=0.95, cal=0.05)
    grid = heatmap_grid([t])
    assert grid["very_sure"][4] == [t]
    assert grid["unsure"][0] == []


def test_high_conf_wrong_lands_top_left() -> None:
    t = _topic("billing", conf=4.5, accuracy=0.10, cal=-0.40)
    grid = heatmap_grid([t])
    assert grid["very_sure"][0] == [t]


def test_medium_conf_medium_score_lands_center() -> None:
    t = _topic("api", conf=3.0, accuracy=0.50, cal=-0.05)
    grid = heatmap_grid([t])
    assert grid["somewhat"][2] == [t]


def test_low_conf_low_score_lands_bottom_left() -> None:
    t = _topic("infra", conf=1.5, accuracy=0.20, cal=0.05)
    grid = heatmap_grid([t])
    assert grid["unsure"][1] == [t]  # score 0.2 → bucket 1 (0.2–0.4)


def test_score_edge_zero_lands_first_bucket() -> None:
    t = _topic("zero", conf=3.0, accuracy=0.0, cal=0.0)
    grid = heatmap_grid([t])
    assert grid["somewhat"][0] == [t]


def test_score_edge_one_lands_last_bucket() -> None:
    t = _topic("perfect", conf=5.0, accuracy=1.0, cal=0.0)
    grid = heatmap_grid([t])
    assert grid["very_sure"][4] == [t]


def test_multiple_topics_share_cell() -> None:
    a = _topic("a", conf=4.0, accuracy=0.85, cal=0.0)
    b = _topic("b", conf=4.2, accuracy=0.90, cal=0.0)
    grid = heatmap_grid([a, b])
    assert len(grid["very_sure"][4]) == 2
