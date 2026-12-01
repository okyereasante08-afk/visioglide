"""Real mouse output (PyAutoGUI) plus global safety hotkeys.

Safety layers:
  1. Starts PAUSED; the developer/helper enables it with F9.
  2. F9 pause/resume and F10 emergency stop work even when the preview window is not
     focused (read directly from Windows with GetAsyncKeyState; Windows-only).
  3. PyAutoGUI failsafe: moving the *physical* mouse into any screen corner raises
     pyautogui.FailSafeException, which the app treats as an emergency stop.
     The head-controlled cursor is kept 1 px away from the corners so head movement
     alone can never trigger it.
  4. The app stops sending moves when the face is lost.
"""
import ctypes

import pyautogui

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0  # default adds a 0.1 s sleep after every call, capping us at ~10 FPS

VK_F8, VK_F9, VK_F10 = 0x77, 0x78, 0x79
HOTKEY_NAMES = {VK_F8: "F8 recalibrate", VK_F9: "F9 pause/resume", VK_F10: "F10 emergency stop"}


def _windows_key_down(vk):
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


class HotKeys:
    """Reports each key once per press (edge detection), not on every frame it is held."""

    def __init__(self, keys=tuple(HOTKEY_NAMES), is_down=_windows_key_down):
        self.keys, self.is_down = keys, is_down
        self.was_down = {k: False for k in keys}

    def poll(self):
        pressed = set()
        for k in self.keys:
            down = self.is_down(k)
            if down and not self.was_down[k]:
                pressed.add(k)
            self.was_down[k] = down
        return pressed


def clamp_off_corners(x, y, screen_w, screen_h):
    """Keep the cursor on screen but never exactly on a failsafe corner pixel."""
    return min(max(x, 1), screen_w - 2), min(max(y, 1), screen_h - 2)


class MouseController:
    def __init__(self, screen_w, screen_h):
        self.screen_w, self.screen_h = screen_w, screen_h
        self.enabled = False

    def move(self, x, y):
        if self.enabled:
            pyautogui.moveTo(*clamp_off_corners(x, y, self.screen_w, self.screen_h))
