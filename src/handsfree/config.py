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

# --- Calibration (neutral pose) ---
CALIB_SAMPLES = 45        # frames of steady head needed (~1.5 s at 30 FPS)
CALIB_MAX_STD_DEG = 1.0   # head counts as "steady" if yaw/pitch std stays below this

# --- Absolute cursor mapping ---
# Head rotation (degrees from neutral) needed to reach the screen edge.
# Smaller = more sensitive. Adjustable at runtime; defaults are a starting guess, not
# measured comfortable ranges (see docs/DECISIONS.md).
YAW_RANGE_DEG = 20.0
PITCH_RANGE_DEG = 15.0
MIN_RANGE_DEG = 5.0
MAX_RANGE_DEG = 45.0

# --- Smoothing (One Euro filter, applied to yaw/pitch in degrees) ---
SMOOTH_MIN_CUTOFF = 0.8   # Hz. Lower = steadier at rest, but more lag
SMOOTH_BETA = 0.05        # Higher = less lag during fast head movement
SMOOTH_D_CUTOFF = 1.0     # Hz. Cutoff for the internal speed estimate (rarely changed)
