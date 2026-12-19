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
YAW_RANGE_DEG = 28.0      # was 20, then 25: developer still found it too fast (2026-12-19)
PITCH_RANGE_DEG = 21.0    # was 15, then 19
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
DWELL_TIME_S = 0.7        # how long the cursor must rest before clicking (developer: 1.0 s too
                          # slow, 0.5 s too fast, 2026-12-19)
DWELL_TIME_MIN_S = 0.3
DWELL_TIME_MAX_S = 3.0
DWELL_RADIUS_PX = 35      # cursor may wander this far and still count as "resting"
DWELL_CLICK_SOUND = True
# Head turned beyond this multiple of the mapping range = "looking away": no dwell clicks.
LOOK_AWAY_FACTOR = 1.3

# --- Cursor mode ---
CURSOR_MODE = "absolute"      # "absolute" (pointer) or "joystick" (relative)
# Joystick: tilt inside the dead zone = no movement; full speed reached at the range angle.
JOY_DEADZONE_DEG = 3.0        # was 4: joystick felt slow/clunky (2026-12-19)
JOY_YAW_RANGE_DEG = 15.0
JOY_PITCH_RANGE_DEG = 12.0
JOY_MAX_SPEED_PX_S = 1400.0   # was 1000
JOY_EXPONENT = 1.5            # >1 makes small tilts slow and precise (was 1.7)
JOY_LOOK_AWAY_FACTOR = 2.0    # beyond this x range the cursor freezes (looking away)

# --- Pointer assistance ---
POST_CLICK_SLOW_S = 1.2       # after a click, limit cursor speed for this long
SLOW_MAX_SPEED_PX_S = 250.0
ATTRACT_STRENGTH = 0.5        # absolute mode: pull this fraction of the way to a target's centre
ATTRACT_RATE_PER_S = 4.0      # joystick mode: how fast the cursor drifts to a target's centre
ATTRACT_MARGIN_PX = 20        # start attracting slightly before the cursor reaches the target
TARGET_MAX_W_PX = 700         # ignore "targets" bigger than this (whole panes, documents)
TARGET_MAX_H_PX = 200
TARGET_PROBE_HZ = 12          # UI Automation lookups per second (each takes ~10-60 ms)

# --- Scrolling ---
SCROLL_INTERVAL_S = 0.12      # one wheel notch every this many seconds while scrolling
SCROLL_DELTA = 120            # one standard mouse-wheel notch
SCROLL_POPUP_TIMEOUT_S = 15   # close the scroll pop-up after this long without use

# --- Head-scroll mode (double nod) ---
NOD_SCROLL_ENABLED = True
NOD_AMPLITUDE_DEG = 7.0       # a nod must move the head at least this far (pitch)
NOD_MAX_DURATION_S = 0.8      # ...and come back within this time
NOD_WINDOW_S = 2.0            # two nods within this time = double nod
NOD_BASELINE_TAU_S = 1.0      # how quickly the "resting pitch" follows slow head movement
HEAD_SCROLL_DEADZONE_DEG = 4.0   # tilt smaller than this = no scrolling
HEAD_SCROLL_RANGE_DEG = 15.0     # tilt for full scroll speed
HEAD_SCROLL_MAX_NOTCHES_S = 10.0 # wheel notches per second at full tilt
HEAD_SCROLL_EXPONENT = 1.5       # >1: small tilts scroll slowly

# --- On-screen keyboard ---
KEY_DWELL_TIME_S = 0.85       # seconds per key (None = same as the click dwell time)
KEY_HEIGHT_PX = 72
KEYBOARD_MAX_W_PX = 1500

# --- Dictation (speech to text, faster-whisper) ---
WHISPER_MODEL = "base.en"     # English-only. "tiny.en" = faster/less accurate, "small.en" = slower/better
DICTATION_MAX_S = 30.0        # recording stops by itself after this long
