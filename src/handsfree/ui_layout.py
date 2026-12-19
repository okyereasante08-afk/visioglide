"""Layouts and logic for the dwell-operated panels (toolbar, scroll pop-up, keyboard).

Pure Python with no windows, so it can be unit-tested. ui.py draws these layouts.
A button is (id, label, rect) with rect = (left, top, right, bottom) relative to its panel.
"""
GAP = 6

TOOLBAR_W, TOOLBAR_BTN_H = 150, 70
SCROLL_W, SCROLL_BTN_H = 170, 76

# Keyboard rows: (key id, width in key units). Every row is 11 units wide.
KEY_ROWS = [
    [(c, 1) for c in "1234567890"] + [("Bksp", 1)],
    [(c, 1) for c in "qwertyuiop"] + [("'", 1)],
    [(c, 1) for c in "asdfghjkl"] + [("?", 1), ("Enter", 1)],
    [("Shift", 1)] + [(c, 1) for c in "zxcvbnm"] + [(",", 1), (".", 1), ("!", 1)],
    [("Hide", 2), ("Move", 2), ("Space", 5), ("Left", 1), ("Right", 1)],
]
ROW_UNITS = 11
SPECIAL_KEYS = {"Bksp": "backspace", "Enter": "enter", "Space": "space",
                "Left": "left", "Right": "right"}


def column_layout(items, width, btn_h, gap=GAP):
    """Stack (id, label) items vertically. Returns (buttons, panel_w, panel_h)."""
    buttons = []
    for i, (bid, label) in enumerate(items):
        top = gap + i * (btn_h + gap)
        buttons.append((bid, label, (gap, top, gap + width, top + btn_h)))
    return buttons, width + 2 * gap, gap + len(items) * (btn_h + gap)


DICTATE_LABELS = {"loading": "Speech\nloading...", "ready": "Dictate",
                  "recording": "● Stop &\ntype", "transcribing": "Typing...",
                  "error": "Speech\nunavailable"}


def toolbar_layout(mode_name, scroll_open=False, keyboard_open=False, head_scroll=False,
                   dictation="ready"):
    scroll_label = ("Head scroll\n(nod x2: off)" if head_scroll
                    else "Close scroll" if scroll_open else "Scroll")
    items = [("scroll", scroll_label),
             ("keyboard", "Hide keys" if keyboard_open else "Keyboard"),
             ("dictate", DICTATE_LABELS.get(dictation, "Dictate")),
             ("mode", f"Mode:\n{mode_name}")]
    return column_layout(items, TOOLBAR_W, TOOLBAR_BTN_H)


def scroll_layout(direction=0):
    up = "▲ Up" + (" ..." if direction > 0 else "")
    down = "▼ Down" + (" ..." if direction < 0 else "")
    return column_layout([("up", up), ("stop", "■ Stop"), ("down", down)], SCROLL_W, SCROLL_BTN_H)


def keyboard_layout(total_w, key_h, shift=False, gap=GAP):
    """Return (buttons, panel_w, panel_h). Letter labels follow the shift state."""
    unit = (total_w - gap * (ROW_UNITS + 1)) / ROW_UNITS
    buttons = []
    for r, row in enumerate(KEY_ROWS):
        x, top = float(gap), gap + r * (key_h + gap)
        for key_id, units in row:
            w = unit * units + gap * (units - 1)
            label = key_id.upper() if (shift and key_id.isalpha() and len(key_id) == 1) else key_id
            if key_id == "Shift" and shift:
                label = "SHIFT"
            buttons.append((key_id, label, (int(x), top, int(x + w), top + key_h)))
            x += w + gap
    return buttons, total_w, gap + len(KEY_ROWS) * (key_h + gap)


class KeyboardLogic:
    """Turns a key id into an action. Shift applies to the next letter only."""

    def __init__(self):
        self.shift = False

    def press(self, key_id):
        """Return ("write", text) | ("press", key_name) | ("hide",) | ("move",) | ("shift",)."""
        if key_id == "Shift":
            self.shift = not self.shift
            return ("shift",)
        if key_id == "Hide":
            return ("hide",)
        if key_id == "Move":
            return ("move",)
        if key_id in SPECIAL_KEYS:
            return ("press", SPECIAL_KEYS[key_id])
        text = key_id.upper() if self.shift and key_id.isalpha() else key_id
        self.shift = False
        return ("write", text)


def place_centred(anchor, size, screen, margin=10):
    """Top-left corner for a panel of `size` centred on `anchor`, kept on screen."""
    (ax, ay), (w, h), (sw, sh) = anchor, size, screen
    x = min(max(int(ax - w / 2), margin), sw - w - margin)
    y = min(max(int(ay - h / 2), margin), sh - h - margin)
    return x, y
