"""Neutral-pose calibration: find the user's own "looking at the screen centre" angles.

Hands-free by design: no key press is needed. The user holds their head still while
looking at the centre of the screen; once enough steady frames are collected, their mean
yaw/pitch becomes the neutral pose. Any movement larger than the steadiness threshold
restarts collection.
"""
from collections import deque

import numpy as np

from . import config


class NeutralCalibrator:
    def __init__(self, n_samples=config.CALIB_SAMPLES, max_std=config.CALIB_MAX_STD_DEG):
        self.n_samples, self.max_std = n_samples, max_std
        self.samples = deque(maxlen=n_samples)
        self.neutral = None  # (yaw, pitch) once calibrated

    @property
    def done(self):
        return self.neutral is not None

    @property
    def progress(self):
        """0.0 to 1.0, for a progress bar."""
        return 1.0 if self.done else len(self.samples) / self.n_samples

    def update(self, yaw, pitch):
        """Feed one frame's angles. Returns True when calibration has just completed."""
        if self.done:
            return False
        self.samples.append((yaw, pitch))
        if len(self.samples) >= 5 and np.std(self.samples, axis=0).max() > self.max_std:
            # Head moved: keep only the latest sample and start collecting again.
            last = self.samples[-1]
            self.samples.clear()
            self.samples.append(last)
            return False
        if len(self.samples) == self.n_samples:
            self.neutral = tuple(float(v) for v in np.mean(self.samples, axis=0))
            return True
        return False

    def reset(self):
        self.samples.clear()
        self.neutral = None
