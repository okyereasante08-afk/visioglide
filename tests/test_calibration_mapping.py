"""Tests for neutral calibration and absolute cursor mapping (no webcam needed)."""
import numpy as np

from handsfree.calibration import NeutralCalibrator
from handsfree.cursor_mapping import AbsoluteMapper


def test_steady_head_calibrates_to_mean():
    cal = NeutralCalibrator(n_samples=30, max_std=1.0)
    rng = np.random.default_rng(0)
    finished = [cal.update(2 + rng.normal(0, 0.2), 5 + rng.normal(0, 0.2)) for _ in range(30)]
    assert finished[-1] and not any(finished[:-1])
    assert abs(cal.neutral[0] - 2) < 0.2 and abs(cal.neutral[1] - 5) < 0.2


def test_movement_restarts_collection():
    cal = NeutralCalibrator(n_samples=30, max_std=1.0)
    for _ in range(20):
        cal.update(0, 0)
    cal.update(15, 0)            # sudden head turn
    assert cal.progress < 0.1 and not cal.done


def test_reset_clears_neutral():
    cal = NeutralCalibrator(n_samples=5)
    for _ in range(5):
        cal.update(1, 1)
    assert cal.done
    cal.reset()
    assert not cal.done and cal.progress == 0


def test_mapping_centre_edges_and_clipping():
    m = AbsoluteMapper(1920, 1080, yaw_range=20, pitch_range=15)
    n = (2.0, 5.0)
    assert m.map(2, 5, n) == (960, 540)          # neutral -> centre (rounded)
    assert m.map(22, 5, n)[0] == 1919            # +range yaw -> right edge
    assert m.map(-18, 5, n)[0] == 0              # -range yaw -> left edge
    assert m.map(2, 20, n)[1] == 0               # look up -> top edge
    assert m.map(2, -10, n)[1] == 1079           # look down -> bottom edge
    assert m.map(90, -90, n) == (1919, 1079)     # beyond range is clipped


def test_sensitivity_scaling_is_clamped():
    m = AbsoluteMapper(1920, 1080, yaw_range=20, pitch_range=15)
    m.scale_sensitivity(2)
    assert (m.yaw_range, m.pitch_range) == (10, 7.5)
    for _ in range(10):
        m.scale_sensitivity(2)
    assert m.yaw_range == 5 and m.pitch_range == 5
