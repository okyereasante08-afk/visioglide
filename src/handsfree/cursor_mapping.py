"""Convert head angles into a screen cursor position.

AbsoluteMapper ("pointer" mode): the head angle relative to neutral sets the cursor
position directly. Turning by +yaw_range degrees reaches the right edge, -yaw_range the
left edge; likewise pitch for top/bottom. A relative "joystick" mode follows next stage.
"""
from . import config


class AbsoluteMapper:
    def __init__(self, screen_w, screen_h, yaw_range=config.YAW_RANGE_DEG,
                 pitch_range=config.PITCH_RANGE_DEG):
        self.screen_w, self.screen_h = screen_w, screen_h
        self.yaw_range, self.pitch_range = yaw_range, pitch_range

    def map(self, yaw, pitch, neutral):
        """Return integer (x, y) screen pixels, clipped to the screen."""
        n_yaw, n_pitch = neutral
        # -1..+1 across the screen; pitch up (+) must move the cursor up (smaller y).
        u = (yaw - n_yaw) / self.yaw_range
        v = -(pitch - n_pitch) / self.pitch_range
        u, v = max(-1.0, min(1.0, u)), max(-1.0, min(1.0, v))
        x = (u + 1) / 2 * (self.screen_w - 1)
        y = (v + 1) / 2 * (self.screen_h - 1)
        return int(round(x)), int(round(y))

    def scale_sensitivity(self, factor):
        """factor > 1 = more sensitive (smaller head movement needed)."""
        clamp = lambda r: max(config.MIN_RANGE_DEG, min(config.MAX_RANGE_DEG, r))
        self.yaw_range = clamp(self.yaw_range / factor)
        self.pitch_range = clamp(self.pitch_range / factor)
