"""Environment smoke test: imports, webcam, and Face Landmarker on one frame.

Run from the project root:  python tests/check_env.py
"""
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import pyautogui

MODEL = Path(__file__).resolve().parent.parent / "models" / "face_landmarker.task"

print(f"OpenCV {cv2.__version__} | MediaPipe {mp.__version__} | NumPy {np.__version__}")
print(f"Screen size (PyAutoGUI): {pyautogui.size()}  failsafe={pyautogui.FAILSAFE}")

cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
ok, frame = False, None
for _ in range(10):  # first frames are often black while the camera warms up
    ok, frame = cap.read()
cap.release()
if not ok:
    raise SystemExit("FAIL: could not read a frame from webcam 0")
print(f"Webcam OK: frame {frame.shape[1]}x{frame.shape[0]}")

options = mp.tasks.vision.FaceLandmarkerOptions(
    base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
    running_mode=mp.tasks.vision.RunningMode.IMAGE,
    num_faces=1,
)
with mp.tasks.vision.FaceLandmarker.create_from_options(options) as landmarker:
    image = mp.Image(image_format=mp.ImageFormat.SRGB,
                     data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    result = landmarker.detect(image)

if result.face_landmarks:
    print(f"Face Landmarker OK: {len(result.face_landmarks[0])} landmarks detected")
else:
    print("Face Landmarker ran, but no face found (face the camera and retry)")
