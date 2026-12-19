"""Eye-tracker side test (experimental; separate from the main HandsFree app).

Run:   .\\.venv\\Scripts\\python.exe experiments\\eye_tracker.py

1. Sit comfortably, face the screen, keep your head still.
2. Calibration: look at each yellow dot until it moves on (9 dots, ~1.8 s each).
3. Validation: 4 more dots measure the accuracy (printed in pixels and approx. degrees).
4. Then a green dot follows your gaze.

Keys:  C  recalibrate          M  move the real mouse with your gaze (off by default)
       S  toggle smoothing      Q / Esc  quit
Safety: mouse movement (M) stops if the face is lost; PyAutoGUI's corner failsafe is on.
"""
import time

import cv2
import numpy as np
import pyautogui

from handsfree.camera import Camera
from handsfree.face_tracker import FaceTracker
from handsfree.gaze import GazeModel, eye_features, grid_points, is_blink
from handsfree.smoothing import OneEuroFilter

WIN = "Eye tracker test"
CAM_W, CAM_H = 1280, 720      # higher resolution than the main app: the iris is tiny
DOT_TIME_S, SETTLE_S = 1.8, 0.6  # per dot; ignore the first 0.6 s (eyes still moving)
VIEW_DIST_CM = 50             # assumed eye-screen distance, only for the degrees estimate
FONT = cv2.FONT_HERSHEY_SIMPLEX
pyautogui.FAILSAFE, pyautogui.PAUSE = True, 0


def screen_px_per_cm():
    """Physical pixel density from Windows (for the accuracy-in-degrees estimate)."""
    import ctypes
    hdc = ctypes.windll.user32.GetDC(0)
    width_mm = ctypes.windll.gdi32.GetDeviceCaps(hdc, 4)  # HORZSIZE
    ctypes.windll.user32.ReleaseDC(0, hdc)
    return (pyautogui.size()[0] / (width_mm / 10)) if width_mm else None


class Session:
    def __init__(self, sw, sh):
        self.sw, self.sh = sw, sh
        self.model = GazeModel()
        self.fx, self.fy = OneEuroFilter(0.5, 0.01), OneEuroFilter(0.5, 0.01)
        self.smooth, self.mouse = True, False
        self.start_calibration()

    def start_calibration(self):
        self.phase = "calibrate"
        self.targets = grid_points(self.sw, self.sh, 3)
        self.valid_targets = grid_points(self.sw, self.sh, 2, margin=0.3)
        self.idx, self.t0 = 0, None
        self.samples = []      # (h, v, target_x, target_y)
        self.errors = []
        self.model = GazeModel()

    def current_targets(self):
        return self.targets if self.phase == "calibrate" else self.valid_targets

    def step_dots(self, feats, now):
        """Show dots one by one and collect samples. Returns the dot to draw."""
        targets = self.current_targets()
        if self.t0 is None:
            self.t0 = now
        dot = targets[self.idx]
        elapsed = now - self.t0
        if elapsed > SETTLE_S and not is_blink(feats):
            if self.phase == "calibrate":
                self.samples.append((feats[0], feats[1], *dot))
            elif self.model.fitted:
                gx, gy = self.model.predict(feats[:2])
                self.errors.append(np.hypot(gx - dot[0], gy - dot[1]))
        if elapsed > DOT_TIME_S:
            self.idx, self.t0 = self.idx + 1, None
            if self.idx >= len(targets):
                self.finish_phase()
        return dot, min(elapsed / DOT_TIME_S, 1.0)

    def finish_phase(self):
        if self.phase == "calibrate":
            s = np.array(self.samples)
            if len(s) < 30:
                print("Too few samples (face lost or eyes closed?). Restarting calibration.")
                self.start_calibration()
                return
            self.model.fit(s[:, :2], s[:, 2:])
            print(f"Calibrated from {len(s)} samples.")
            self.phase, self.idx, self.t0 = "validate", 0, None
        else:
            if self.errors:
                err = float(np.mean(self.errors))
                msg = f"Validation: mean error {err:.0f} px"
                ppcm = screen_px_per_cm()
                if ppcm:
                    deg = np.degrees(np.arctan((err / ppcm) / VIEW_DIST_CM))
                    msg += f" (~{deg:.1f} deg at {VIEW_DIST_CM} cm)"
                print(msg)
                self.result = msg
            self.phase = "track"


def draw_camera_inset(canvas, frame, feats):
    small = cv2.resize(frame, (320, 180))
    canvas[10:190, 10:330] = small
    if feats:
        txt = f"h {feats[0]:.3f}  v {feats[1]:+.3f}  open {feats[2]:.2f}"
        cv2.putText(canvas, txt, (10, 215), FONT, 0.6, (200, 200, 200), 1)


def main():
    sw, sh = pyautogui.size()
    cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)
    cv2.setWindowProperty(WIN, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    sess = Session(sw, sh)
    sess.result = ""
    print(__doc__)
    with Camera(width=CAM_W, height=CAM_H) as cam, FaceTracker() as tracker:
        while True:
            frame = cam.read()
            if frame is None:
                break
            now = time.perf_counter()
            h, w = frame.shape[:2]
            feats = eye_features(tracker.process(frame), w, h)
            canvas = np.zeros((sh, sw, 3), np.uint8)
            draw_camera_inset(canvas, frame, feats)

            if feats is None:
                cv2.putText(canvas, "NO FACE", (sw // 2 - 80, sh // 2), FONT, 1.5,
                            (0, 0, 255), 3)
                sess.fx.reset(), sess.fy.reset()
            elif sess.phase in ("calibrate", "validate"):
                dot, prog = sess.step_dots(feats, now)
                colour = (0, 255, 255) if sess.phase == "calibrate" else (255, 200, 0)
                cv2.circle(canvas, dot, 22, colour, 2)
                cv2.circle(canvas, dot, 6, colour, -1)
                cv2.ellipse(canvas, dot, (32, 32), -90, 0, 360 * prog, colour, 3)
                label = ("Look at the yellow dot" if sess.phase == "calibrate"
                         else "Validation: look at the blue dot")
                cv2.putText(canvas, label, (sw // 2 - 200, sh - 40), FONT, 1, colour, 2)
            elif not is_blink(feats):
                gx, gy = sess.model.predict(feats[:2])
                if sess.smooth:
                    gx, gy = sess.fx(gx, now), sess.fy(gy, now)
                gx, gy = int(np.clip(gx, 1, sw - 2)), int(np.clip(gy, 1, sh - 2))
                cv2.circle(canvas, (gx, gy), 18, (0, 255, 0), -1)
                if sess.mouse:
                    pyautogui.moveTo(gx, gy)

            if sess.phase == "track":
                info = (f"{sess.result} | C recalibrate | M mouse {'ON' if sess.mouse else 'off'}"
                        f" | S smoothing {'ON' if sess.smooth else 'off'} | Q quit")
                cv2.putText(canvas, info, (10, sh - 20), FONT, 0.7, (200, 200, 200), 2)
                for t in sess.valid_targets + sess.targets:  # reference marks
                    cv2.drawMarker(canvas, t, (80, 80, 80), cv2.MARKER_CROSS, 20, 1)
            cv2.imshow(WIN, canvas)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("c"):
                sess.start_calibration()
            elif key == ord("m"):
                sess.mouse = not sess.mouse
            elif key == ord("s"):
                sess.smooth = not sess.smooth
    cv2.destroyAllWindows()


if __name__ == "__main__":
    try:
        main()
    except pyautogui.FailSafeException:
        print("Failsafe: mouse moved to a screen corner. Stopped.")
