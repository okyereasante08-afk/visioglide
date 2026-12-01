"""Head-pose estimation (yaw, pitch, roll) from face landmarks using OpenCV solvePnP.

solvePnP ("Perspective-n-Point") finds the rotation and translation that best map known
3-D points (a generic face model) onto their observed 2-D positions in the image.
The model below is an approximate *average* face, not measured per user, so each person
has a resting-angle offset. Calibration (a later stage) removes it.

Sign conventions (as seen in the on-screen, mirrored preview):
    yaw   > 0 : face turns toward the right of the screen
    pitch > 0 : face tilts up
    roll  > 0 : head tilts clockwise on screen (toward the right of the screen)
"""
import cv2
import numpy as np

# Generic 3-D face model, arbitrary units (only the rotation is used).
# Axes match the camera: x = image right, y = image down, z = away from camera.
MODEL_POINTS = np.array([
    (0.0, 0.0, 0.0),         # nose tip (closest to camera)
    (0.0, 330.0, 65.0),      # chin
    (-225.0, -170.0, 135.0), # outer eye corner, image-left
    (225.0, -170.0, 135.0),  # outer eye corner, image-right
    (-150.0, 150.0, 125.0),  # mouth corner, image-left
    (150.0, 150.0, 125.0),   # mouth corner, image-right
])

# Initial pose guess: facing the camera, roughly arm's length away.
_RVEC0 = np.zeros((3, 1))
_TVEC0 = np.array([[0.0], [0.0], [2500.0]])


# MediaPipe indices in MODEL_POINTS order. The model only sees the image it is given, so
# 33/61 are always the eye/mouth corner on image-left and 263/291 on image-right, whether
# or not the frame was mirrored (verified on live frames, 2026-12-01).
LANDMARK_INDICES = [1, 152, 33, 263, 61, 291]


def camera_matrix(width, height):
    """Approximate pinhole camera intrinsics.

    Assumption: focal length ~= image width in pixels (typical for a ~60 degree laptop webcam)
    and no lens distortion. Good enough for relative head angles; not a calibrated camera.
    """
    f = float(width)
    return np.array([[f, 0, width / 2], [0, f, height / 2], [0, 0, 1]], dtype=np.float64)


class HeadPoseEstimator:
    def __init__(self, width, height):
        self.width, self.height = width, height
        self.K = camera_matrix(width, height)
        self.dist = np.zeros(4)
        self.idx = LANDMARK_INDICES
        self.rvec, self.tvec = _RVEC0.copy(), _TVEC0.copy()

    def image_points(self, landmarks):
        """Pick the 6 model landmarks and convert them to pixel coordinates."""
        return (landmarks[self.idx, :2] * (self.width, self.height)).astype(np.float64)

    def estimate(self, landmarks):
        """Return (yaw, pitch, roll) in degrees from normalised landmarks, or None."""
        return self.estimate_from_points(self.image_points(landmarks))

    def estimate_from_points(self, image_points):
        # Start from the previous frame's pose: faster and avoids flipping between solutions.
        ok, rvec, tvec = cv2.solvePnP(MODEL_POINTS, image_points, self.K, self.dist,
                                      rvec=self.rvec.copy(), tvec=self.tvec.copy(),
                                      useExtrinsicGuess=True, flags=cv2.SOLVEPNP_ITERATIVE)
        if not ok or tvec[2, 0] <= 0:  # solution behind the camera = invalid
            self.reset()
            return None
        self.rvec, self.tvec = rvec, tvec
        R, _ = cv2.Rodrigues(rvec)
        (ax, ay, az), *_ = cv2.RQDecomp3x3(R)  # rotation about x, y, z in degrees
        return -ay, -ax, az  # convert to yaw, pitch, roll with the conventions above

    def reset(self):
        """Forget the previous pose (e.g. after the face is lost)."""
        self.rvec, self.tvec = _RVEC0.copy(), _TVEC0.copy()

    def nose_direction(self, length=800.0):
        """Pixel endpoints of a line pointing straight out of the face from the nose tip."""
        pts3d = np.array([[0.0, 0.0, 0.0], [0.0, 0.0, -length]])
        pts2d, _ = cv2.projectPoints(pts3d, self.rvec, self.tvec, self.K, self.dist)
        (x0, y0), (x1, y1) = pts2d.reshape(2, 2)
        return (int(x0), int(y0)), (int(x1), int(y1))
