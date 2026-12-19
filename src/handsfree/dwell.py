"""Dwell clicking: click when the cursor rests in one spot for a set time.

Rules (designed against the "Midas touch" problem, where everything you look at or
rest on gets clicked):
  - The cursor must stay within `radius` px of where it stopped for `dwell_time` s.
  - After a click, the cursor must leave that spot before another click can happen.
  - After reset() (start, resume, recalibrate, face lost) the same applies: you must
    move first, so pausing over a button never causes a surprise click.
"""
import math

from . import config


class DwellClicker:
    def __init__(self, dwell_time=config.DWELL_TIME_S, radius=config.DWELL_RADIUS_PX):
        self.dwell_time, self.radius = dwell_time, radius
        self.reset()

    def reset(self):
        self.anchor = None   # where the current rest started
        self.start = None    # when it started
        self.armed = False   # True once the cursor has moved since the last click/reset

    def update(self, pos, t, dwell_time=None):
        """Feed the cursor position (px) at time t (s).

        dwell_time overrides the default for this frame (e.g. shorter on keyboard keys).
        Returns (progress 0..1, click_now). Progress is 0 while moving or not armed.
        """
        needed = self.dwell_time if dwell_time is None else dwell_time
        if self.anchor is None or math.dist(pos, self.anchor) > self.radius:
            if self.anchor is not None:
                self.armed = True  # the cursor genuinely moved
            self.anchor, self.start = pos, t
            return 0.0, False
        if not self.armed:
            return 0.0, False
        progress = min((t - self.start) / needed, 1.0)
        if progress >= 1.0:
            self.armed = False
            return 1.0, True
        return progress, False

    def change_time(self, delta):
        self.dwell_time = round(min(config.DWELL_TIME_MAX_S,
                                    max(config.DWELL_TIME_MIN_S, self.dwell_time + delta)), 2)
