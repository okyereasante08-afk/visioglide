"""Tests for the experimental eye-gaze features and calibration mapping (synthetic data)."""
import numpy as np

from handsfree.gaze import EYES, GazeModel, eye_features, grid_points, is_blink


def face(h_ratio=0.5, v_off=0.0, open_px=8.0, w=640, hgt=480):
    """478 fake landmarks (normalised) with both irises at the given position."""
    lm = np.zeros((478, 3), np.float32)
    for (a, b, up, lo, iris), x0 in zip(EYES, (200, 400)):
        ax, bx, y = x0, x0 + 60, 240          # 60 px wide eye, horizontal
        ix, iy = ax + h_ratio * 60, y + v_off * 60
        for idx, (px, py) in {a: (ax, y), b: (bx, y), up: ((ax + bx) / 2, y - open_px / 2),
                              lo: ((ax + bx) / 2, y + open_px / 2), iris: (ix, iy)}.items():
            lm[idx, :2] = (px / w, py / hgt)
    return lm


def test_eye_features_ratios():
    h, v, openness = eye_features(face(0.3, 0.05), 640, 480)
    assert abs(h - 0.3) < 1e-4 and abs(v - 0.05) < 1e-4 and abs(openness - 8 / 60) < 1e-4


def test_blink_and_missing():
    assert is_blink(eye_features(face(open_px=2.0), 640, 480))
    assert eye_features(None, 640, 480) is None
    assert eye_features(np.zeros((468, 3)), 640, 480) is None  # no iris landmarks


def test_model_recovers_mapping():
    rng = np.random.default_rng(0)
    hv = rng.uniform([0.35, -0.05], [0.65, 0.05], size=(200, 2))
    true = np.column_stack([1920 * (hv[:, 0] - 0.35) / 0.3, 1080 * (hv[:, 1] + 0.05) / 0.1])
    model = GazeModel().fit(hv + rng.normal(0, 0.002, hv.shape), true)
    err = np.hypot(*(model.predict(hv) - true).T)
    assert err.mean() < 30  # pixels, with feature noise


def test_grid_points():
    pts = grid_points(1920, 1080, 3)
    assert len(pts) == 9 and pts[0] == (192, 108) and pts[-1] == (1728, 972)
