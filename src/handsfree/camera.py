"""Webcam capture wrapper around OpenCV VideoCapture."""
import cv2

from . import config


class Camera:
    """Opens the webcam and returns BGR frames. Use as a context manager."""

    def __init__(self, index=config.CAMERA_INDEX, width=config.FRAME_WIDTH,
                 height=config.FRAME_HEIGHT, mirror=config.MIRROR):
        self.index, self.width, self.height, self.mirror = index, width, height, mirror
        self.cap = None

    def __enter__(self):
        # CAP_DSHOW (DirectShow) opens much faster than the default backend on Windows.
        self.cap = cv2.VideoCapture(self.index, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            raise RuntimeError(f"Could not open webcam {self.index}")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        for _ in range(5):  # discard dark warm-up frames
            self.cap.read()
        return self

    def read(self):
        """Return the next frame (BGR numpy array), or None if the read failed."""
        ok, frame = self.cap.read()
        if not ok:
            return None
        return cv2.flip(frame, 1) if self.mirror else frame

    def __exit__(self, *exc):
        if self.cap is not None:
            self.cap.release()
