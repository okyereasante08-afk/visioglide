"""Live preview: landmarks, head pose, calibration and a *virtual* cursor (real mouse not moved).

Run:  python -m handsfree.face_preview

Keys (for the developer / helper during testing):
    C        restart neutral calibration
    + / -    more / less sensitive
    Q / Esc  quit
"""
import time
from collections import deque

import cv2
import numpy as np
import pyautogui

from .calibration import NeutralCalibrator
from .camera import Camera
from .cursor_mapping import AbsoluteMapper
from .face_tracker import FaceTracker, to_pixels
from .head_pose import HeadPoseEstimator

FONT = cv2.FONT_HERSHEY_SIMPLEX
MAP_W = 192  # width of the mini screen map drawn in the preview, pixels


def put(frame, text, row, colour=(255, 255, 0)):
    cv2.putText(frame, text, (10, 25 + 25 * row), FONT, 0.6, colour, 2)


def draw_screen_map(frame, mapper, cursor):
    """Mini rectangle representing the monitor, with the virtual cursor position."""
    h, w = frame.shape[:2]
    map_h = int(MAP_W * mapper.screen_h / mapper.screen_w)
    x0, y0 = w - MAP_W - 10, h - map_h - 10
    cv2.rectangle(frame, (x0, y0), (x0 + MAP_W, y0 + map_h), (255, 255, 255), 1)
    cv2.drawMarker(frame, (x0 + MAP_W // 2, y0 + map_h // 2), (128, 128, 128),
                   cv2.MARKER_CROSS, 10, 1)
    if cursor is not None:
        cx = x0 + int(cursor[0] / mapper.screen_w * MAP_W)
        cy = y0 + int(cursor[1] / mapper.screen_h * map_h)
        cv2.circle(frame, (cx, cy), 5, (0, 165, 255), -1)


def draw_calibration(frame, calibrator):
    h, w = frame.shape[:2]
    msg = "Look at the CENTRE of your screen and hold still"
    (tw, _), _ = cv2.getTextSize(msg, FONT, 0.6, 2)
    cv2.putText(frame, msg, ((w - tw) // 2, h // 2 - 40), FONT, 0.6, (0, 255, 255), 2)
    bar_w = int(300 * calibrator.progress)
    x0, y0 = (w - 300) // 2, h // 2 - 25
    cv2.rectangle(frame, (x0, y0), (x0 + 300, y0 + 12), (255, 255, 255), 1)
    cv2.rectangle(frame, (x0, y0), (x0 + bar_w, y0 + 12), (0, 255, 255), -1)


def main():
    screen_w, screen_h = pyautogui.size()
    mapper = AbsoluteMapper(screen_w, screen_h)
    calibrator = NeutralCalibrator()
    fps, last = 0.0, time.perf_counter()
    pose_est = None
    history = deque(maxlen=30)  # ~1 s of (yaw, pitch) at 30 FPS, for the jitter readout

    with Camera() as cam, FaceTracker() as tracker:
        while True:
            frame = cam.read()
            if frame is None:
                print("Frame read failed; stopping.")
                break
            h, w = frame.shape[:2]
            if pose_est is None:
                pose_est = HeadPoseEstimator(w, h)
            landmarks = tracker.process(frame)
            cursor = None

            if landmarks is not None:
                for x, y in to_pixels(landmarks, w, h):
                    cv2.circle(frame, (int(x), int(y)), 1, (0, 255, 0), -1)
                for x, y in pose_est.image_points(landmarks).astype(int):
                    cv2.circle(frame, (int(x), int(y)), 4, (0, 0, 255), -1)
                put(frame, "Face OK", 0, (0, 255, 0))

                pose = pose_est.estimate(landmarks)
                if pose is not None:
                    yaw, pitch, roll = pose
                    history.append((yaw, pitch))
                    p0, p1 = pose_est.nose_direction()
                    cv2.line(frame, p0, p1, (255, 0, 255), 2)
                    put(frame, f"Yaw {yaw:+6.1f}  Pitch {pitch:+6.1f}  Roll {roll:+6.1f}", 2)
                    if len(history) == history.maxlen:
                        jy, jp = np.std(history, axis=0)
                        put(frame, f"Jitter (1 s std): yaw {jy:.2f}  pitch {jp:.2f} deg", 3)

                    if not calibrator.done:
                        if calibrator.update(yaw, pitch):
                            print(f"Calibrated neutral: yaw {calibrator.neutral[0]:+.1f}, "
                                  f"pitch {calibrator.neutral[1]:+.1f}")
                    else:
                        cursor = mapper.map(yaw, pitch, calibrator.neutral)
            else:
                pose_est.reset()
                history.clear()
                put(frame, "No face", 0, (0, 0, 255))

            if calibrator.done:
                ny, npi = calibrator.neutral
                put(frame, f"Neutral: yaw {ny:+.1f} pitch {npi:+.1f}  |  Range: "
                           f"+/-{mapper.yaw_range:.0f} x +/-{mapper.pitch_range:.0f} deg", 4)
                if cursor is not None:
                    put(frame, f"Virtual cursor: {cursor[0]}, {cursor[1]}", 5, (0, 165, 255))
            else:
                draw_calibration(frame, calibrator)
            draw_screen_map(frame, mapper, cursor)

            now = time.perf_counter()
            fps = 0.9 * fps + 0.1 * (1.0 / max(now - last, 1e-6))  # smoothed FPS
            last = now
            put(frame, f"FPS: {fps:.1f}", 1)
            cv2.imshow("HandsFree - preview (C recalibrate, +/- sensitivity, Q quit)", frame)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("c"):
                calibrator.reset()
            elif key in (ord("+"), ord("=")):
                mapper.scale_sensitivity(1.25)
            elif key in (ord("-"), ord("_")):
                mapper.scale_sensitivity(0.8)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
