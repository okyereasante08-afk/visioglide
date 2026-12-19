"""Convert head angles into cursor movement.

AbsoluteMapper ("pointer" mode): the head angle relative to neutral sets the cursor
position directly. Turning by +yaw_range degrees reaches the right edge, and so on.

JoystickMapper ("relative" mode): tilting beyond a small dead zone moves the cursor at a
speed that grows with the tilt angle; holding the head near neutral keeps it still.
Needs only small head movements, but is slower than absolute mode for long distances.

Both expose target(yaw, pitch, neutral, current, dt) -> (x, y) as floats.
"""
import math

from . import config


class _Mapper:
    look_away_factor = config.LOOK_AWAY_FACTOR
    stateful = False  # True if the next position depends on the current one

    def __init__(self, screen_w, screen_h, yaw_range, pitch_range):
        self.screen_w, self.screen_h = screen_w, screen_h
        self.yaw_range, self.pitch_range = yaw_range, pitch_range

    def is_looking_away(self, yaw, pitch, neutral, factor=None):
        """True if the head is turned well beyond the range (the user is probably
        looking away from the screen rather than pointing)."""
        f = self.look_away_factor if factor is None else factor
        return (abs(yaw - neutral[0]) > f * self.yaw_range
                or abs(pitch - neutral[1]) > f * self.pitch_range)

    def scale_sensitivity(self, factor):
        """factor > 1 = more sensitive (smaller head movement needed)."""
        clamp = lambda r: max(config.MIN_RANGE_DEG, min(config.MAX_RANGE_DEG, r))
        self.yaw_range = clamp(self.yaw_range / factor)
        self.pitch_range = clamp(self.pitch_range / factor)

    def _clip(self, x, y):
        return (min(max(x, 0.0), self.screen_w - 1.0), min(max(y, 0.0), self.screen_h - 1.0))


class AbsoluteMapper(_Mapper):
    name = "Absolute"

    def __init__(self, screen_w, screen_h, yaw_range=config.YAW_RANGE_DEG,
                 pitch_range=config.PITCH_RANGE_DEG):
        super().__init__(screen_w, screen_h, yaw_range, pitch_range)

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

    def target(self, yaw, pitch, neutral, current=None, dt=0.0):
        return tuple(float(v) for v in self.map(yaw, pitch, neutral))


class JoystickMapper(_Mapper):
    name = "Joystick"
    stateful = True
    look_away_factor = config.JOY_LOOK_AWAY_FACTOR

    def __init__(self, screen_w, screen_h, yaw_range=config.JOY_YAW_RANGE_DEG,
                 pitch_range=config.JOY_PITCH_RANGE_DEG, deadzone=config.JOY_DEADZONE_DEG,
                 max_speed=config.JOY_MAX_SPEED_PX_S, exponent=config.JOY_EXPONENT):
        super().__init__(screen_w, screen_h, yaw_range, pitch_range)
        self.deadzone, self.max_speed, self.exponent = deadzone, max_speed, exponent

    def _axis(self, delta, rng):
        """-1..+1 speed fraction for one axis: 0 inside the dead zone, 1 at the range."""
        mag = abs(delta) - self.deadzone
        if mag <= 0:
            return 0.0
        u = min(mag / max(rng - self.deadzone, 1e-6), 1.0)
        return math.copysign(u ** self.exponent, delta)

    def velocity(self, yaw, pitch, neutral):
        """Cursor velocity in px/s (pitch up = cursor up)."""
        vx = self.max_speed * self._axis(yaw - neutral[0], self.yaw_range)
        vy = -self.max_speed * self._axis(pitch - neutral[1], self.pitch_range)
        return vx, vy

    def target(self, yaw, pitch, neutral, current=None, dt=0.0):
        if current is None:
            current = ((self.screen_w - 1) / 2, (self.screen_h - 1) / 2)
        vx, vy = self.velocity(yaw, pitch, neutral)
        return self._clip(current[0] + vx * dt, current[1] + vy * dt)
