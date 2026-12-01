"""HandsFree main loop: webcam -> landmarks -> head pose -> calibration -> smoothing
-> cursor mapping -> (optional) real mouse movement.

Run:  python -m handsfree.app

Global keys (work even when this window is not focused):
    F8   recalibrate (also pauses the mouse)
    F9   pause / resume real mouse control (starts PAUSED)
    F10  emergency stop (quit)
Failsafe: move the physical mouse into any screen corner to stop.
Preview-window keys: C recalibrate, P pause/resume, +/- sensitivity, Q/Esc quit.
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
from .mouse_control import VK_F8, VK_F9, VK_F10, HotKeys, MouseController
from .smoothing import PoseSmoother

FONT = cv2.FONT_HERSHEY_SIMPLEX
MAP_W = 192  # width of the mini screen map drawn in the preview, pixels
WINDOW = "HandsFree (F9 pause/resume, F10 stop, F8 recalibrate)"


def put(frame, text, row, colour=(255, 255, 0)):
    cv2.putText(frame, text, (10, 25 + 25 * row), FONT, 0.6, colour, 2)


def draw_screen_map(frame, mapper, cursor):
    """Mini rectangle representing the monitor, with the cursor position."""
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


def jitter_text(label, hist):
    if len(hist) < hist.maxlen:
        return f"{label} --"
    jy, jp = np.std(hist, axis=0)
    return f"{label} yaw {jy:.2f} pitch {jp:.2f}"


def run():
    screen_w, screen_h = pyautogui.size()
    mapper = AbsoluteMapper(screen_w, screen_h)
    calibrator = NeutralCalibrator()
    smoother = PoseSmoother()
    mouse = MouseController(screen_w, screen_h)
    hotkeys = HotKeys()
    fps, last = 0.0, time.perf_counter()
    pose_est = None
    raw_hist, smooth_hist = deque(maxlen=30), deque(maxlen=30)  # ~1 s, for jitter readout

    def recalibrate():
        calibrator.reset()
        smoother.reset()
        mouse.enabled = False

    def toggle_pause():
        if calibrator.done:
            mouse.enabled = not mouse.enabled
            print("Mouse control", "ACTIVE" if mouse.enabled else "PAUSED")

    with Camera() as cam, FaceTracker() as tracker:
        while True:
            pressed = hotkeys.poll()
            if VK_F10 in pressed:
                print("Emergency stop (F10).")
                break
            if VK_F8 in pressed:
                recalibrate()
            if VK_F9 in pressed:
                toggle_pause()

            frame = cam.read()
            if frame is None:
                print("Frame read failed; stopping.")
                break
            now = time.perf_counter()
            h, w = frame.shape[:2]
            if pose_est is None:
                pose_est = HeadPoseEstimator(w, h)
            landmarks = tracker.process(frame)
            cursor = None

            pose = pose_est.estimate(landmarks) if landmarks is not None else None
            if pose is not None:
                for x, y in to_pixels(landmarks, w, h):
                    cv2.circle(frame, (int(x), int(y)), 1, (0, 255, 0), -1)
                p0, p1 = pose_est.nose_direction()
                cv2.line(frame, p0, p1, (255, 0, 255), 2)

                yaw, pitch, roll = pose
                s_yaw, s_pitch = smoother(yaw, pitch, now)
                raw_hist.append((yaw, pitch))
                smooth_hist.append((s_yaw, s_pitch))
                put(frame, f"Yaw {yaw:+6.1f}  Pitch {pitch:+6.1f}  Roll {roll:+6.1f}", 1)
                put(frame, "Jitter deg (1 s std): " + jitter_text("raw", raw_hist)
                    + " | " + jitter_text("smooth", smooth_hist), 2)

                if not calibrator.done:
                    if calibrator.update(yaw, pitch):
                        print(f"Calibrated neutral: yaw {calibrator.neutral[0]:+.1f}, "
                              f"pitch {calibrator.neutral[1]:+.1f}. Press F9 to start.")
                else:
                    cursor = mapper.map(s_yaw, s_pitch, calibrator.neutral)
                    try:
                        mouse.move(*cursor)
                    except pyautogui.FailSafeException:
                        print("Failsafe: physical mouse moved to a screen corner. Stopping.")
                        break
            else:
                # Face lost: freeze the cursor (no moves sent) and start smoothing afresh.
                pose_est.reset()
                smoother.reset()
                raw_hist.clear()
                smooth_hist.clear()
                put(frame, "NO FACE - cursor frozen", 1, (0, 0, 255))

            if calibrator.done:
                state, colour = (("MOUSE ACTIVE (F9 pause)", (0, 0, 255)) if mouse.enabled
                                 else ("MOUSE PAUSED (F9 start)", (0, 255, 0)))
                put(frame, state, 3, colour)
                put(frame, f"Range +/-{mapper.yaw_range:.0f} x +/-{mapper.pitch_range:.0f} deg"
                           f"  (+/- to adjust)", 4)
            else:
                draw_calibration(frame, calibrator)
            draw_screen_map(frame, mapper, cursor)

            fps = 0.9 * fps + 0.1 * (1.0 / max(now - last, 1e-6))  # smoothed FPS
            last = now
            put(frame, f"FPS: {fps:.1f}", 0)
            cv2.imshow(WINDOW, frame)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("c"):
                recalibrate()
            elif key == ord("p"):
                toggle_pause()
            elif key in (ord("+"), ord("=")):
                mapper.scale_sensitivity(1.25)
            elif key in (ord("-"), ord("_")):
                mapper.scale_sensitivity(0.8)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    run()
