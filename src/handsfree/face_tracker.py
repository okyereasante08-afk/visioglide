"""Facial landmark tracking using the pretrained MediaPipe Face Landmarker model.

The model (third-party, not developed in this project) returns 478 landmarks per face.
x and y are normalised to 0-1 across the image width/height; z is relative depth.
"""
import time

import cv2
import mediapipe as mp
import numpy as np

from . import config

vision = mp.tasks.vision


class FaceTracker:
    """Runs Face Landmarker frame by frame in VIDEO mode (reuses tracking between frames)."""

    def __init__(self, model_path=config.MODEL_PATH):
        options = vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(model_path)),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=1,
            min_face_detection_confidence=config.MIN_DETECTION_CONFIDENCE,
            min_tracking_confidence=config.MIN_TRACKING_CONFIDENCE,
        )
        self._landmarker = vision.FaceLandmarker.create_from_options(options)
        self._t0 = time.perf_counter()
        self._last_ts = -1

    def process(self, frame_bgr):
        """Return landmarks as an (N, 3) float array of normalised x, y, z, or None if no face."""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        # VIDEO mode requires strictly increasing timestamps in milliseconds.
        ts = max(int((time.perf_counter() - self._t0) * 1000), self._last_ts + 1)
        self._last_ts = ts
        result = self._landmarker.detect_for_video(image, ts)
        if not result.face_landmarks:
            return None
        return np.array([(p.x, p.y, p.z) for p in result.face_landmarks[0]], dtype=np.float32)

    def close(self):
        self._landmarker.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def to_pixels(landmarks, width, height):
    """Convert normalised landmarks to integer pixel (x, y) coordinates."""
    return (landmarks[:, :2] * (width, height)).astype(np.int32)
