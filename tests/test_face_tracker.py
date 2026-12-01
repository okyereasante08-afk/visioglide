"""Automated checks that need no webcam or face."""
import numpy as np

from handsfree import config
from handsfree.face_tracker import FaceTracker, to_pixels


def test_model_file_exists():
    assert config.MODEL_PATH.is_file()


def test_blank_frame_returns_none():
    with FaceTracker() as tracker:
        for _ in range(3):  # also checks timestamps stay valid across calls
            assert tracker.process(np.zeros((480, 640, 3), np.uint8)) is None


def test_to_pixels():
    lm = np.array([[0.5, 0.25, 0.0], [1.0, 1.0, 0.0]], np.float32)
    assert to_pixels(lm, 640, 480).tolist() == [[320, 120], [640, 480]]
