"""Continuous scrolling, started/stopped from the dwell scroll pop-up."""
from . import config


class ScrollController:
    def __init__(self, interval=config.SCROLL_INTERVAL_S, max_burst=3):
        self.interval, self.max_burst = interval, max_burst
        self.direction = 0  # +1 up, -1 down, 0 stopped
        self._next_t = None

    @property
    def active(self):
        return self.direction != 0

    def start(self, direction, now):
        self.direction = 1 if direction > 0 else -1
        self._next_t = now

    def stop(self):
        self.direction = 0
        self._next_t = None

    def tick(self, now):
        """Return the signed number of wheel notches due now (0 if none)."""
        if not self.active:
            return 0
        n = 0
        while now >= self._next_t and n < self.max_burst:
            n += 1
            self._next_t += self.interval
        if now >= self._next_t:  # fell far behind (e.g. a slow frame): don't burst-scroll
            self._next_t = now + self.interval
        return n * self.direction
