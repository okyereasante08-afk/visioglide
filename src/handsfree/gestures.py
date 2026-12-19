"""Head gestures (developed for this project, not a pretrained model).

NodDetector: recognises a deliberate "double nod" (two quick up-down head nods) from the
head pitch angle. Used to switch head-scroll mode on and off.

How it works:
  - A slowly-moving baseline follows the head pitch, so ordinary looking up/down at the
    screen does not count: only QUICK movements away from the baseline do.
  - An "excursion" starts when pitch moves more than `amplitude` degrees from the
    baseline, and counts as a nod only if the head comes back within `max_duration` s.
    Holding the head tilted (e.g. looking at the bottom of the screen) is not a nod.
  - A double nod = two nods in the SAME direction within `window` s. A single nod that
    overshoots (down, then briefly up past neutral) gives one down and one up excursion,
    so it does not trigger by itself.
"""
import math
from collections import deque

from . import config


class NodDetector:
    RETURN_FRACTION = 0.4  # excursion ends when pitch is back within 40 % of the amplitude

    def __init__(self, amplitude=config.NOD_AMPLITUDE_DEG,
                 max_duration=config.NOD_MAX_DURATION_S, window=config.NOD_WINDOW_S,
                 baseline_tau=config.NOD_BASELINE_TAU_S, count=2):
        self.amplitude, self.max_duration = amplitude, max_duration
        self.window, self.baseline_tau, self.count = window, baseline_tau, count
        self.gesture_start = None  # start time of the last detected double nod
        self.reset()

    def reset(self):
        self.baseline = None
        self.excursion = None   # (sign, start time) while the head is away from baseline
        self.nods = deque()     # (start time, end time, sign) of completed nods
        self._last_t = None

    def update(self, pitch, t):
        """Feed one pitch sample (degrees) at time t (s). Returns True on a double nod."""
        if self.baseline is None:
            self.baseline, self._last_t = pitch, t
            return False
        dt, self._last_t = max(t - self._last_t, 0.0), t
        dev = pitch - self.baseline

        if self.excursion is None:
            if abs(dev) > self.amplitude:
                self.excursion = (math.copysign(1, dev), t)
            else:  # follow slow changes only while the head is near the baseline
                self.baseline += (1 - math.exp(-dt / self.baseline_tau)) * dev
        else:
            sign, start = self.excursion
            if sign * dev < self.RETURN_FRACTION * self.amplitude:  # came back
                self.excursion = None
                if t - start <= self.max_duration:
                    self.nods.append((start, t, sign))
                if sign * dev < -self.amplitude:  # overshot straight into the other side
                    self.excursion = (-sign, t)
            elif t - start > self.max_duration:  # held tilted: not a nod, new baseline
                self.excursion = None
                self.baseline = pitch

        while self.nods and t - self.nods[0][0] > self.window:
            self.nods.popleft()
        for sign in (1, -1):
            same = [n for n in self.nods if n[2] == sign]
            if len(same) >= self.count:
                self.gesture_start = min(n[0] for n in self.nods)
                self.nods.clear()
                return True
        return False


class HeadScroll:
    """Head-scroll mode: head tilted up/down from where it was when the mode started
    scrolls up/down; the further the tilt, the faster. Small tilts (dead zone) do nothing.
    Returns whole wheel notches to send each frame."""

    def __init__(self, deadzone=config.HEAD_SCROLL_DEADZONE_DEG,
                 full_deg=config.HEAD_SCROLL_RANGE_DEG,
                 max_rate=config.HEAD_SCROLL_MAX_NOTCHES_S,
                 exponent=config.HEAD_SCROLL_EXPONENT):
        self.deadzone, self.full_deg = deadzone, full_deg
        self.max_rate, self.exponent = max_rate, exponent
        self.active = False
        self.anchor = None      # screen point being scrolled (cursor is frozen there)
        self.ref_pitch = 0.0
        self._accum = 0.0

    def start(self, anchor, ref_pitch):
        self.active, self.anchor, self.ref_pitch, self._accum = True, anchor, ref_pitch, 0.0

    def stop(self):
        self.active, self.anchor, self._accum = False, None, 0.0

    def rate(self, pitch):
        """Signed notches per second (+ = scroll up, head tilted up)."""
        mag = abs(pitch - self.ref_pitch) - self.deadzone
        if mag <= 0:
            return 0.0
        u = min(mag / max(self.full_deg - self.deadzone, 1e-6), 1.0)
        return math.copysign(self.max_rate * u ** self.exponent, pitch - self.ref_pitch)

    def notches(self, pitch, dt):
        if not self.active:
            return 0
        self._accum += self.rate(pitch) * dt
        n = int(self._accum)  # truncates toward zero for both directions
        self._accum -= n
        return n
