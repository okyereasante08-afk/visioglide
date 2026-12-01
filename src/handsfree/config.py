"""Central settings. Change values here rather than inside modules."""
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = PROJECT_ROOT / "models" / "face_landmarker.task"

CAMERA_INDEX = 0
FRAME_WIDTH = 640    # low resolution keeps CPU load manageable on an 8 GB laptop
FRAME_HEIGHT = 480
MIRROR = True        # flip horizontally so the preview behaves like a mirror

# Face Landmarker confidence thresholds (0-1). Lower = detects more easily, more false positives.
MIN_DETECTION_CONFIDENCE = 0.5
MIN_TRACKING_CONFIDENCE = 0.5
