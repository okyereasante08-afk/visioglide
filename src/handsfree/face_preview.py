"""Live preview: webcam + facial landmarks + FPS. Press Q or Esc to quit.

Run:  python -m handsfree.face_preview
"""
import time

import cv2

from .camera import Camera
from .face_tracker import FaceTracker, to_pixels

# A few landmark indices worth highlighting (MediaPipe face mesh numbering).
# These are the points head-pose estimation will use in the next stage.
KEY_POINTS = {"nose tip": 1, "chin": 152, "eye outer A": 33, "eye outer B": 263,
              "mouth corner A": 61, "mouth corner B": 291}


def main():
    fps, last = 0.0, time.perf_counter()
    with Camera() as cam, FaceTracker() as tracker:
        while True:
            frame = cam.read()
            if frame is None:
                print("Frame read failed; stopping.")
                break
            h, w = frame.shape[:2]
            landmarks = tracker.process(frame)

            if landmarks is not None:
                pts = to_pixels(landmarks, w, h)
                for x, y in pts:
                    cv2.circle(frame, (int(x), int(y)), 1, (0, 255, 0), -1)
                for idx in KEY_POINTS.values():
                    cv2.circle(frame, (int(pts[idx][0]), int(pts[idx][1])), 4, (0, 0, 255), -1)
                status, colour = f"Face: {len(landmarks)} landmarks", (0, 255, 0)
            else:
                status, colour = "No face", (0, 0, 255)

            now = time.perf_counter()
            fps = 0.9 * fps + 0.1 * (1.0 / max(now - last, 1e-6))  # smoothed FPS
            last = now
            cv2.putText(frame, status, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, colour, 2)
            cv2.putText(frame, f"FPS: {fps:.1f}", (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                        (255, 255, 0), 2)
            cv2.imshow("HandsFree - face preview (Q to quit)", frame)
            if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                break
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
