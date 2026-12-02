"""Small always-on-top, click-through ring drawn around the real cursor (dwell countdown).

Built with tkinter (part of Python). Windows-only details:
  - '-transparentcolor' makes the background colour fully see-through.
  - WS_EX_TRANSPARENT makes the whole window ignore the mouse, so clicks land on
    whatever is underneath. WS_EX_NOACTIVATE / WS_EX_TOOLWINDOW stop it stealing
    keyboard focus or appearing in the taskbar.
The window stays shown all the time; "hiding" just clears the drawing, because
showing/hiding a window can steal focus from the app being clicked.
"""
import ctypes
import tkinter as tk

SIZE = 64
KEY = "#ff00ff"  # this colour becomes transparent
GWL_EXSTYLE = -20
WS_EX_LAYERED, WS_EX_TRANSPARENT = 0x00080000, 0x00000020
WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE = 0x00000080, 0x08000000


class DwellOverlay:
    def __init__(self):
        self.root = tk.Tk()
        self.root.overrideredirect(True)          # no title bar / border
        self.root.attributes("-topmost", True)
        self.root.configure(bg=KEY)
        self.root.attributes("-transparentcolor", KEY)
        self.canvas = tk.Canvas(self.root, width=SIZE, height=SIZE, bg=KEY,
                                highlightthickness=0)
        self.canvas.pack()
        self.root.geometry(f"{SIZE}x{SIZE}+0+0")
        self.root.update()
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(self.root.winfo_id())
        style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT
                              | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
        self._drawn = False

    def show(self, x, y, progress):
        """Draw the countdown ring centred on screen point (x, y)."""
        self.root.geometry(f"+{x - SIZE // 2}+{y - SIZE // 2}")
        self.canvas.delete("all")
        pad = 6
        box = (pad, pad, SIZE - pad, SIZE - pad)
        self.canvas.create_oval(*box, outline="#808080", width=2)
        self.canvas.create_arc(*box, start=90, extent=-359.9 * progress, style=tk.ARC,
                               outline="#ff8c00", width=6)
        self._drawn = True
        self.root.update()

    def clear(self):
        if self._drawn:
            self.canvas.delete("all")
            self._drawn = False
        self.root.update()

    def close(self):
        self.root.destroy()
