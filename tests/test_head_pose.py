"""Synthetic head-pose tests: project the face model at a known pose, check it is recovered.

No webcam needed. This checks the maths and the sign conventions, not real-world accuracy.
"""
import math

import cv2
import numpy as np

from handsfree.head_pose import LANDMARK_INDICES, MODEL_POINTS, HeadPoseEstimator

W, H = 640, 480


def project(rvec):
    est = HeadPoseEstimator(W, H)
    pts, _ = cv2.projectPoints(MODEL_POINTS, np.array(rvec, float),
                               np.array([0.0, 0.0, 2500.0]), est.K, est.dist)
    return pts.reshape(-1, 2)


def solve(rvec):
    return HeadPoseEstimator(W, H).estimate_from_points(project(rvec))


def test_frontal_is_zero():
    assert np.allclose(solve([0, 0, 0]), (0, 0, 0), atol=0.5)


def test_recovers_single_axis_angles():
    r = math.radians(20)
    yaw, pitch, roll = solve([0, -r, 0])
    assert abs(yaw - 20) < 0.5 and abs(pitch) < 0.5 and abs(roll) < 0.5
    yaw, pitch, roll = solve([-r, 0, 0])
    assert abs(pitch - 20) < 0.5 and abs(yaw) < 0.5 and abs(roll) < 0.5
    yaw, pitch, roll = solve([0, 0, r])
    assert abs(roll - 20) < 0.5 and abs(yaw) < 0.5 and abs(pitch) < 0.5


def test_sign_conventions_match_image():
    """Positive angles must look the way the docstring says on screen."""
    r = math.radians(20)
    nose, chin, eye_l, eye_r, mouth_l, mouth_r = range(6)

    p = project([0, -r, 0])                       # yaw +20
    assert solve([0, -r, 0])[0] > 0
    assert p[nose, 0] > (p[eye_l, 0] + p[eye_r, 0]) / 2   # nose shifts toward screen right

    p0, p = project([0, 0, 0]), project([-r, 0, 0])   # pitch +20
    rel = lambda q: q[nose, 1] - (q[eye_l, 1] + q[mouth_l, 1]) / 2
    assert rel(p) < rel(p0)                           # nose moves up relative to face

    p = project([0, 0, r])                        # roll +20
    assert p[eye_r, 1] > p[eye_l, 1]              # screen-right eye lower = clockwise tilt


def test_eye_and_mouth_order_is_left_then_right():
    # Model x must increase left-to-right for each landmark pair, matching image-left 33/61.
    assert LANDMARK_INDICES[2:] == [33, 263, 61, 291]
    assert MODEL_POINTS[2, 0] < MODEL_POINTS[3, 0] and MODEL_POINTS[4, 0] < MODEL_POINTS[5, 0]
