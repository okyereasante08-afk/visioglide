"""HandsFree: webcam-based hands-free computer control (CENG 291 prototype)."""
import ctypes

# Use real screen pixels everywhere. Without this, on a display scaled to e.g. 125%,
# Windows reports scaled coordinates to some APIs (UI Automation, tkinter) but not others,
# and the cursor, overlays and target detection would disagree.
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor DPI aware
except (AttributeError, OSError):
    pass
