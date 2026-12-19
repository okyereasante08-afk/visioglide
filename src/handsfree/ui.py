"""On-screen windows: dwell countdown ring, toolbar, scroll pop-up and keyboard (tkinter).

All windows are:
  - always on top,
  - click-through (WS_EX_TRANSPARENT): real clicks and wheel events pass to the app below,
  - never focused (WS_EX_NOACTIVATE), so typing still goes to the user's app.
HandsFree's own buttons are therefore "pressed" internally: the app checks whether the
cursor is over one of them (hit()) and runs its action on dwell, without a real click.
Panels are hidden by moving them off-screen, because showing/hiding a window can steal
keyboard focus from the user's app.
"""
import ctypes
import tkinter as tk
from dataclasses import dataclass

from . import config, ui_layout

user32 = ctypes.windll.user32
GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT = 0x00080000, 0x00000020
WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x00000080, 0x08000000
LWA_ALPHA = 0x2
PANEL_ALPHA = 235  # 0-255; slightly see-through so the content behind stays readable
OFFSCREEN = -20000
KEY_COLOUR = "#ff00ff"  # made fully transparent in the ring window

BG, BTN, BTN_HOVER, BTN_ACTIVE, TEXT = "#1e1e1e", "#3a3a3a", "#ff8c00", "#2e7d32", "#ffffff"


def make_passive(win, opaque=True):
    """Make a Tk window click-through, non-focusable and absent from the taskbar.

    WS_EX_TRANSPARENT (click-through) only works together with WS_EX_LAYERED, and Windows
    does not draw a layered window at all until its opacity is set, hence the
    SetLayeredWindowAttributes call. Windows that set their own transparency through Tk
    (the ring's -transparentcolor) pass opaque=False so it is not overwritten.
    """
    win.update_idletasks()
    hwnd = user32.GetParent(win.winfo_id())
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT
                          | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
    if opaque:
        user32.SetLayeredWindowAttributes(hwnd, 0, PANEL_ALPHA, LWA_ALPHA)
    return hwnd


def _toplevel(root, w, h, bg):
    win = tk.Toplevel(root)
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    win.configure(bg=bg)
    win.geometry(f"{w}x{h}+{OFFSCREEN}+{OFFSCREEN}")
    return win


@dataclass(frozen=True)
class Hit:
    panel: str
    button: str
    rect: tuple  # screen (left, top, right, bottom)


class Panel:
    """A window of large buttons operated by dwell."""

    def __init__(self, root, name, font_size=14):
        self.name, self.font = name, ("Segoe UI", font_size, "bold")
        self.win = _toplevel(root, 10, 10, BG)
        self.canvas = tk.Canvas(self.win, width=10, height=10, bg=BG, highlightthickness=0)
        self.canvas.pack()
        make_passive(self.win)
        self.buttons, self.size = [], (10, 10)
        self.x = self.y = OFFSCREEN
        self.visible = False
        self.hover = None
        self.active = set()  # button ids drawn as "on"

    def set_layout(self, layout):
        self.buttons, w, h = layout
        if (w, h) != self.size:
            self.size = (int(w), int(h))
            self.canvas.config(width=self.size[0], height=self.size[1])
            self._place()
        self.redraw()

    def _place(self):
        # Apply immediately (update_idletasks): a second geometry() call made while an
        # earlier one is still pending is silently lost by Tk, which left panels off-screen.
        self.win.geometry(f"{self.size[0]}x{self.size[1]}+{self.x}+{self.y}")
        self.win.update_idletasks()

    def show_at(self, x, y):
        self.x, self.y, self.visible = int(x), int(y), True
        self._place()
        self.win.lift()

    def hide(self):
        self.visible, self.hover = False, None
        self.x = self.y = OFFSCREEN
        self._place()

    def hit(self, pos):
        if not self.visible:
            return None
        px, py = pos[0] - self.x, pos[1] - self.y
        for bid, _, (l, t, r, b) in self.buttons:
            if l <= px <= r and t <= py <= b:
                return Hit(self.name, bid, (self.x + l, self.y + t, self.x + r, self.y + b))
        return None

    def set_hover(self, bid):
        if bid != self.hover:
            self.hover = bid
            self.redraw()

    def redraw(self):
        c = self.canvas
        c.delete("all")
        for bid, label, (l, t, r, b) in self.buttons:
            fill = BTN_HOVER if bid == self.hover else BTN_ACTIVE if bid in self.active else BTN
            c.create_rectangle(l, t, r, b, fill=fill, outline="#5a5a5a", width=1)
            c.create_text((l + r) / 2, (t + b) / 2, text=label, fill=TEXT, font=self.font,
                          justify="center")


class DwellRing:
    """Transparent, click-through ring around the cursor showing dwell progress."""
    SIZE = 64

    def __init__(self, root):
        self.win = _toplevel(root, self.SIZE, self.SIZE, KEY_COLOUR)
        self.win.attributes("-transparentcolor", KEY_COLOUR)
        self.canvas = tk.Canvas(self.win, width=self.SIZE, height=self.SIZE, bg=KEY_COLOUR,
                                highlightthickness=0)
        self.canvas.pack()
        make_passive(self.win, opaque=False)
        self._drawn = False

    def show(self, x, y, progress):
        s = self.SIZE
        self.win.geometry(f"+{int(x) - s // 2}+{int(y) - s // 2}")
        self.win.lift()
        self.canvas.delete("all")
        box = (6, 6, s - 6, s - 6)
        self.canvas.create_oval(*box, outline="#808080", width=2)
        self.canvas.create_arc(*box, start=90, extent=-359.9 * progress, style=tk.ARC,
                               outline="#ff8c00", width=6)
        self._drawn = True

    def clear(self):
        if self._drawn:
            self.canvas.delete("all")
            self._drawn = False


class UiManager:
    def __init__(self, screen_w, screen_h):
        self.screen = (screen_w, screen_h)
        self.root = tk.Tk()
        self.root.withdraw()
        self.toolbar = Panel(self.root, "toolbar")
        self.scroll = Panel(self.root, "scroll", font_size=16)
        self.keyboard = Panel(self.root, "keyboard", font_size=18)
        self.ring = DwellRing(self.root)  # created last so it sits above the panels
        self.panels = [self.keyboard, self.scroll, self.toolbar]
        self.keyboard_at_top = False
        kb_w = min(config.KEYBOARD_MAX_W_PX, screen_w - 40)
        self._kb_w = kb_w
        self.set_keyboard_shift(False)
        self.scroll.set_layout(ui_layout.scroll_layout())
        self.root.update()

    # --- toolbar ---
    def show_toolbar(self, mode_name, dictation="ready"):
        self.update_toolbar(mode_name, dictation=dictation)
        _, w, h = ui_layout.toolbar_layout(mode_name)
        self.toolbar.show_at(self.screen[0] - w - 10, (self.screen[1] - h) // 2)

    def update_toolbar(self, mode_name, head_scroll=False, dictation="ready"):
        self.toolbar.active = ({"scroll"} if head_scroll else set()) | (
            {"dictate"} if dictation == "recording" else set())
        self.toolbar.set_layout(ui_layout.toolbar_layout(
            mode_name, self.scroll.visible, self.keyboard.visible, head_scroll, dictation))

    # --- scroll pop-up ---
    def show_scroll(self, anchor):
        self.scroll.show_at(*ui_layout.place_centred(anchor, self.scroll.size, self.screen))

    def set_scroll_direction(self, direction):
        self.scroll.set_layout(ui_layout.scroll_layout(direction))

    # --- keyboard ---
    def set_keyboard_shift(self, shift):
        self.keyboard.active = {"Shift"} if shift else set()
        self.keyboard.set_layout(ui_layout.keyboard_layout(self._kb_w, config.KEY_HEIGHT_PX, shift))

    def show_keyboard(self):
        w, h = self.keyboard.size
        x = (self.screen[0] - w) // 2
        y = 10 if self.keyboard_at_top else self.screen[1] - h - 60  # clear of the taskbar
        self.keyboard.show_at(x, y)

    def move_keyboard(self):
        self.keyboard_at_top = not self.keyboard_at_top
        self.show_keyboard()

    # --- common ---
    def hit(self, pos):
        for p in self.panels:
            h = p.hit(pos)
            if h:
                return h
        return None

    def set_hover(self, hit):
        for p in self.panels:
            p.set_hover(hit.button if hit and hit.panel == p.name else None)

    def update(self):
        self.root.update()

    def close(self):
        self.root.destroy()
