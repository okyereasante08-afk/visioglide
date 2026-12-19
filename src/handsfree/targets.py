"""Find what is under the cursor using Windows UI Automation (the accessibility interface
screen readers use). Runs in a background thread because each lookup takes ~10-60 ms.

Only small interactive elements count as targets; big panes/documents are ignored so
the cursor is not dragged to the middle of a whole window.

Title-bar buttons: apps that draw their own title bar (VS Code, Chrome, Edge...) report
a big pane at the Minimize/Maximize/Close buttons instead of the buttons themselves.
So near the top of a window, the window's caption buttons are looked up by name
(cached for a few seconds per window) and used instead.
"""
import ctypes
import ctypes.wintypes as wt
import os
import threading
import time
from dataclasses import dataclass

from . import config

# UI Automation control type IDs -> short role names
CLICKABLE = {50000: "button", 50002: "checkbox", 50003: "combobox", 50004: "edit",
             50005: "link", 50007: "listitem", 50011: "menuitem", 50013: "radio",
             50019: "tab", 50024: "treeitem", 50031: "splitbutton"}
SCROLLABLE = {50014: "scrollbar", 50027: "thumb"}
CAPTION_NAMES = ("Minimize", "Minimise", "Maximize", "Maximise", "Restore", "Restore Down",
                 "Close")
CAPTION_ZONE_PX = 80     # only look for caption buttons this close to a window's top edge
CAPTION_CACHE_S = 3.0
GA_ROOT = 2


@dataclass(frozen=True)
class Target:
    kind: str    # "click" or "scroll"
    role: str    # e.g. "tab", "button", "scrollbar"
    rect: tuple  # (left, top, right, bottom) screen pixels
    name: str


def classify(control_type, rect, max_w=config.TARGET_MAX_W_PX, max_h=config.TARGET_MAX_H_PX):
    """Return (kind, role) for an element, or None if it is not a useful target."""
    w, h = rect[2] - rect[0], rect[3] - rect[1]
    if w <= 0 or h <= 0:
        return None
    if control_type in SCROLLABLE:
        return "scroll", SCROLLABLE[control_type]
    if control_type in CLICKABLE and w <= max_w and h <= max_h:
        return "click", CLICKABLE[control_type]
    return None


def caption_hit(pt, buttons):
    """Return the Target among cached caption buttons [(rect, name)] containing pt."""
    for rect, name in buttons:
        if rect[0] <= pt[0] <= rect[2] and rect[1] <= pt[1] <= rect[3]:
            return Target("click", "button", rect, name)
    return None


def _load_uia():
    import comtypes.client
    comtypes.client.GetModule("UIAutomationCore.dll")  # generates bindings on first use
    from comtypes.gen import UIAutomationClient as UIA
    return UIA


class TargetProbe:
    """Call set_point() every frame; read latest() for the element found there."""

    def __init__(self, hz=config.TARGET_PROBE_HZ):
        self._interval = 1.0 / hz
        self._point = None
        self._target = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self.error = None
        _load_uia()  # generate bindings in the main thread, before the worker starts
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def set_point(self, pt):
        with self._lock:
            self._point = (int(pt[0]), int(pt[1]))

    def latest(self):
        with self._lock:
            return self._target

    def close(self):
        self._stop.set()

    def _run(self):
        try:
            import comtypes
            import comtypes.client
            comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
            uia_mod = _load_uia()
            uia = comtypes.client.CreateObject(uia_mod.CUIAutomation,
                                               interface=uia_mod.IUIAutomation)
        except Exception as exc:  # no UI Automation: the app still works without attraction
            self.error = exc
            print(f"Target detection unavailable: {exc}")
            return
        own_pid = os.getpid()
        caption_cond = uia.CreateAndCondition(
            uia.CreatePropertyCondition(uia_mod.UIA_ControlTypePropertyId, 50000),
            uia.CreateOrConditionFromArray([uia.CreatePropertyCondition(
                uia_mod.UIA_NamePropertyId, n) for n in CAPTION_NAMES]))
        caption_cache = {}  # top-level hwnd -> (time, [(rect, name)])
        while not self._stop.wait(self._interval):
            with self._lock:
                pt = self._point
            if pt is None:
                continue
            result = None
            try:
                el = uia.ElementFromPoint(uia_mod.tagPOINT(*pt))
                if el.CurrentProcessId != own_pid:  # ignore our own windows
                    r = el.CurrentBoundingRectangle
                    rect = (r.left, r.top, r.right, r.bottom)
                    kind_role = classify(el.CurrentControlType, rect)
                    if kind_role:
                        result = Target(*kind_role, rect, (el.CurrentName or "")[:40])
                    else:
                        result = self._caption_target(uia, uia_mod, pt, caption_cond,
                                                      caption_cache)
            except Exception:
                result = None  # element vanished mid-query etc.
            with self._lock:
                self._target = result

    @staticmethod
    def _caption_target(uia, uia_mod, pt, cond, cache):
        user32 = ctypes.windll.user32
        top = user32.GetAncestor(user32.WindowFromPoint(wt.POINT(*pt)), GA_ROOT)
        r = wt.RECT()
        if not top or not user32.GetWindowRect(top, ctypes.byref(r)):
            return None
        if not 0 <= pt[1] - r.top <= CAPTION_ZONE_PX:
            return None
        now = time.monotonic()
        stamp, buttons = cache.get(top, (-1e9, None))
        if buttons is None or now - stamp > CAPTION_CACHE_S:
            found = uia.ElementFromHandle(top).FindAll(uia_mod.TreeScope_Descendants, cond)
            buttons = []
            for i in range(found.Length):
                e = found.GetElement(i)
                b = e.CurrentBoundingRectangle
                if b.right > b.left and b.bottom > b.top:
                    buttons.append(((b.left, b.top, b.right, b.bottom), e.CurrentName))
            if len(cache) > 20:
                cache.clear()
            cache[top] = (now, buttons)
        return caption_hit(pt, buttons)
