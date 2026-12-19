"""Webcam eye-gaze estimation (EXPERIMENTAL side test, not part of the main app).

Iris landmarks come from the pretrained MediaPipe Face Landmarker (landmarks 468-477).
Developed in this project: the eye features and the calibration mapping below.

Eye features (per eye, then averaged over both eyes):
  h = where the iris centre sits along the line from one eye corner to the other
      (0 = first corner, 1 = second corner); changes with left/right gaze.
  v = how far the iris centre is above/below that corner line, divided by eye width;
      changes with up/down gaze (weaker signal than h: webcam vertical gaze is hard).
  openness = lid gap / eye width, used to drop blink frames.
Using ratios relative to the eye corners makes the features fairly insensitive to small
head shifts and to head roll, but NOT to head rotation: keep the head still after
calibrating, or recalibrate.

GazeModel maps (h, v) to screen pixels with a 2nd-order polynomial fitted by ridge
least squares to the samples collected while the user looks at calibration dots.
"""
import numpy as np

# (corner A, corner B, upper lid, lower lid, iris centre) for each eye
EYES = [(33, 133, 159, 145, 468), (362, 263, 386, 374, 473)]
BLINK_OPENNESS = 0.12


def eye_features(landmarks, width, height):
    """Return (h, v, openness) averaged over both eyes, or None without iris landmarks."""
    if landmarks is None or len(landmarks) < 478:
        return None
    pts = landmarks[:, :2] * (width, height)  # pixels, so x and y use the same scale
    feats = []
    for a_i, b_i, up_i, lo_i, iris_i in EYES:
        a, b, iris = pts[a_i], pts[b_i], pts[iris_i]
        e = b - a
        n2 = float(e @ e)
        if n2 < 1e-6:
            return None
        d = iris - a
        h = float(d @ e) / n2
        v = float(e[0] * d[1] - e[1] * d[0]) / n2  # 2-D cross product: + = below the line
        openness = float(np.linalg.norm(pts[lo_i] - pts[up_i])) / np.sqrt(n2)
        feats.append((h, v, openness))
    return tuple(float(x) for x in np.mean(feats, axis=0))


def is_blink(features):
    return features is None or features[2] < BLINK_OPENNESS


def _design(hv):
    hv = np.atleast_2d(np.asarray(hv, dtype=np.float64))
    h, v = hv[:, 0], hv[:, 1]
    return np.column_stack([np.ones_like(h), h, v, h * v, h * h, v * v])


class GazeModel:
    def __init__(self, ridge=1e-4):
        self.ridge = ridge
        self.coef = None   # (6, 2)
        self.mean = None   # feature normalisation
        self.scale = None

    @property
    def fitted(self):
        return self.coef is not None

    def fit(self, features, targets):
        """features: (N, 2) (h, v) samples; targets: (N, 2) screen points they looked at."""
        f = np.asarray(features, dtype=np.float64)
        self.mean, self.scale = f.mean(axis=0), f.std(axis=0) + 1e-9
        x = _design((f - self.mean) / self.scale)
        y = np.asarray(targets, dtype=np.float64)
        a = x.T @ x + self.ridge * len(x) * np.eye(x.shape[1])
        self.coef = np.linalg.solve(a, x.T @ y)
        return self

    def predict(self, hv):
        """(h, v) -> (x, y) screen pixels (floats)."""
        x = _design((np.asarray(hv, dtype=np.float64) - self.mean) / self.scale)
        out = x @ self.coef
        return tuple(out[0]) if out.shape[0] == 1 else out


def grid_points(screen_w, screen_h, n=3, margin=0.1):
    """n x n calibration targets, `margin` (fraction of the screen) from the edges."""
    xs = np.linspace(margin * screen_w, (1 - margin) * screen_w, n)
    ys = np.linspace(margin * screen_h, (1 - margin) * screen_h, n)
    order = [(x, y) for y in ys for x in xs]
    return [(int(x), int(y)) for x, y in order]
