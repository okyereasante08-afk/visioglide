"""Jitter reduction with the One Euro filter (Casiez, Roussel & Vogel, CHI 2012).

A low-pass filter whose cutoff frequency rises with movement speed:
  - head nearly still -> low cutoff -> strong smoothing (removes jitter)
  - head moving fast  -> high cutoff -> little smoothing (keeps lag low)
Tuning: lower min_cutoff = less jitter but more lag at rest;
        higher beta      = less lag during fast movement.
"""
import math

from . import config


def _alpha(dt, cutoff):
    tau = 1.0 / (2 * math.pi * cutoff)
    return 1.0 / (1.0 + tau / dt)


class OneEuroFilter:
    def __init__(self, min_cutoff=config.SMOOTH_MIN_CUTOFF, beta=config.SMOOTH_BETA,
                 d_cutoff=config.SMOOTH_D_CUTOFF):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.reset()

    def reset(self):
        self.x_prev = self.dx_prev = self.t_prev = None

    def __call__(self, x, t):
        """Filter value x measured at time t (seconds)."""
        if self.t_prev is None:
            self.x_prev, self.dx_prev, self.t_prev = x, 0.0, t
            return x
        dt = t - self.t_prev
        if dt <= 0:
            return self.x_prev
        a_d = _alpha(dt, self.d_cutoff)
        dx = a_d * (x - self.x_prev) / dt + (1 - a_d) * self.dx_prev   # smoothed speed
        a = _alpha(dt, self.min_cutoff + self.beta * abs(dx))
        x_hat = a * x + (1 - a) * self.x_prev
        self.x_prev, self.dx_prev, self.t_prev = x_hat, dx, t
        return x_hat


class PoseSmoother:
    """One independent One Euro filter each for yaw and pitch."""

    def __init__(self, **kwargs):
        self.yaw, self.pitch = OneEuroFilter(**kwargs), OneEuroFilter(**kwargs)

    def __call__(self, yaw, pitch, t):
        return self.yaw(yaw, t), self.pitch(pitch, t)

    def reset(self):
        self.yaw.reset()
        self.pitch.reset()
