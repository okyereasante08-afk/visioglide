"""Pointer assistance, applied after head-to-cursor mapping (developed for this project).

1. Post-click slow-down: for a short time after each click the cursor's speed is capped,
   so the user can settle on the next nearby target (e.g. the next key) without overshoot.
2. Target attraction ("magnetism"): when the cursor is on, or just next to, a clickable
   element (button, tab, icon, link, key...) it is pulled toward that element's centre.
   In absolute mode this halves cursor motion inside a target, which also makes the
   cursor feel slower and "stickier" over targets.
"""
import math

from . import config


def inside(pt, rect, margin=0.0):
    """rect is (left, top, right, bottom) in screen pixels."""
    x, y = pt
    left, top, right, bottom = rect
    return left - margin <= x <= right + margin and top - margin <= y <= bottom + margin


def centre(rect):
    return (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2


class PointerAssist:
    def __init__(self, slow_s=config.POST_CLICK_SLOW_S, slow_speed=config.SLOW_MAX_SPEED_PX_S,
                 strength=config.ATTRACT_STRENGTH, rate=config.ATTRACT_RATE_PER_S,
                 margin=config.ATTRACT_MARGIN_PX):
        self.slow_s, self.slow_speed = slow_s, slow_speed
        self.strength, self.rate, self.margin = strength, rate, margin
        self.slow_until = -math.inf

    def note_click(self, now):
        self.slow_until = now + self.slow_s

    def slowed(self, now):
        return now < self.slow_until

    def apply(self, target, current, now, dt, rect=None, stateful=False):
        """Return the assisted cursor position (floats).

        target:  where the mapper wants the cursor this frame
        current: where the cursor is now (None if unknown)
        rect:    clickable element near the cursor, or None
        stateful: True in joystick mode (pull gradually instead of by a fixed fraction,
                  because there the position carries over from frame to frame)
        """
        x, y = float(target[0]), float(target[1])
        if rect is not None and inside((x, y), rect, self.margin):
            cx, cy = centre(rect)
            a = (1.0 - math.exp(-self.rate * dt)) if stateful else self.strength
            x += a * (cx - x)
            y += a * (cy - y)
        if current is not None and self.slowed(now) and dt > 0:
            dx, dy = x - current[0], y - current[1]
            dist, cap = math.hypot(dx, dy), self.slow_speed * dt
            if dist > cap:
                x, y = current[0] + dx * cap / dist, current[1] + dy * cap / dist
        return x, y
