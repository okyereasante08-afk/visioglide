"""Real mouse output (PyAutoGUI) plus global safety hotkeys.

Safety layers:
  1. Starts PAUSED; enabled with a hotkey after calibration.
  2. Global hotkeys work even when the preview window is not focused (read directly from
     Windows with GetAsyncKeyState; Windows-only). Each action has an F-key and a
     Ctrl+Alt combination, because laptop F-keys often need Fn held down.
  3. Physical-mouse takeover: if the real mouse is moved away from where HandsFree put
     the cursor, head control pauses automatically.
  4. PyAutoGUI failsafe: moving the physical mouse into any screen corner raises
     pyautogui.FailSafeException, which the app treats as an emergency stop.
     The head-controlled cursor is kept 1 px away from the corners so head movement
     alone can never trigger it.
  5. The app stops sending moves when the face is lost.
"""
import ctypes
import math

import pyautogui

from . import config

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0  # default adds a 0.1 s sleep after every call, capping us at ~10 FPS

VK_CONTROL, VK_ALT = 0x11, 0x12
VK_F8, VK_F9, VK_F10 = 0x77, 0x78, 0x79

# action -> list of key chords (all keys in a chord must be held together)
VK_F6, VK_F7 = 0x75, 0x76

BINDINGS = {
    "mode": [(VK_F6,), (VK_CONTROL, VK_ALT, ord("M"))],
    "dwell": [(VK_F7,), (VK_CONTROL, VK_ALT, ord("D"))],
    "recalibrate": [(VK_F8,), (VK_CONTROL, VK_ALT, ord("C"))],
    "pause": [(VK_F9,), (VK_CONTROL, VK_ALT, ord("P"))],
    "stop": [(VK_F10,), (VK_CONTROL, VK_ALT, ord("Q"))],
}


def _windows_key_down(vk):
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


def _wheel(delta):
    """Send a mouse-wheel event at the current cursor position (+ = up)."""
    ctypes.windll.user32.mouse_event(0x0800, 0, 0, int(delta), 0)  # MOUSEEVENTF_WHEEL


class HotKeys:
    """Reports each action once per press (edge detection), not on every frame it is held."""

    def __init__(self, bindings=None, is_down=_windows_key_down):
        self.bindings = BINDINGS if bindings is None else bindings
        self.is_down = is_down
        self.was_down = {(a, c): False for a, chords in self.bindings.items() for c in chords}

    def poll(self):
        """Return the set of action names triggered since the last poll."""
        triggered = set()
        for (action, chord), was in self.was_down.items():
            down = all(self.is_down(k) for k in chord)
            if down and not was:
                triggered.add(action)
            self.was_down[(action, chord)] = down
        return triggered


def clamp_off_corners(x, y, screen_w, screen_h):
    """Keep the cursor on screen but never exactly on a failsafe corner pixel."""
    return min(max(x, 1), screen_w - 2), min(max(y, 1), screen_h - 2)


class MouseController:
    def __init__(self, screen_w, screen_h, takeover_px=config.TAKEOVER_PX,
                 get_pos=pyautogui.position, move_to=pyautogui.moveTo, click=pyautogui.click,
                 wheel=_wheel):
        self.screen_w, self.screen_h = screen_w, screen_h
        self.takeover_px = takeover_px
        self._get_pos, self._move_to, self._click = get_pos, move_to, click
        self._wheel = wheel
        self._enabled = False
        self._last = None  # where we last put the cursor

    @property
    def enabled(self):
        return self._enabled

    @enabled.setter
    def enabled(self, value):
        self._enabled = bool(value)
        self._last = None  # don't compare against a position from before a pause

    def move(self, x, y):
        """Move the real cursor if enabled. Returns False if a physical-mouse takeover
        was detected (control is then paused), True otherwise."""
        if not self._enabled:
            return True
        if self._last is not None:
            px, py = self._get_pos()
            if math.hypot(px - self._last[0], py - self._last[1]) > self.takeover_px:
                self.enabled = False
                return False
        target = clamp_off_corners(x, y, self.screen_w, self.screen_h)
        self._move_to(*target)
        self._last = target
        return True

    def click(self):
        """Left-click at the current cursor position (only while enabled)."""
        if self._enabled:
            self._click()
            return True
        return False

    def scroll_at(self, delta, x, y):
        """Scroll the content at (x, y) without leaving the cursor there.

        Windows sends wheel input to whatever is under the cursor, so the cursor jumps to
        (x, y), scrolls, and returns within the same call (not visible in practice).
        """
        if not self._enabled:
            return False
        px, py = self._get_pos()
        self._move_to(x, y)
        self._wheel(delta)
        self._move_to(px, py)
        return True
