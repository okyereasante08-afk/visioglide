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
YAW_RANGE_DEG = 25.0      # was 20: developer found 20/15 slightly too fast
PITCH_RANGE_DEG = 19.0    # was 15
MIN_RANGE_DEG = 5.0
MAX_RANGE_DEG = 45.0

# --- Smoothing (One Euro filter, applied to yaw/pitch in degrees) ---
SMOOTH_MIN_CUTOFF = 0.8   # Hz. Lower = steadier at rest, but more lag
SMOOTH_BETA = 0.20        # Higher = less lag during fast head movement
SMOOTH_D_CUTOFF = 1.0     # Hz. Cutoff for the internal speed estimate (rarely changed)

# --- Safety ---
# If the physical mouse ends up this many pixels away from where HandsFree last put the
# cursor, someone is using the real mouse: head control pauses automatically.
TAKEOVER_PX = 30

# --- Dwell clicking ---
# Starting values, not validated with users. Suitable dwell times vary a lot per person.
DWELL_TIME_S = 1.0        # how long the cursor must rest before clicking
DWELL_TIME_MIN_S = 0.3
DWELL_TIME_MAX_S = 3.0
DWELL_RADIUS_PX = 35      # cursor may wander this far and still count as "resting"
DWELL_CLICK_SOUND = True
# Head turned beyond this multiple of the mapping range = "looking away": no dwell clicks.
LOOK_AWAY_FACTOR = 1.3
