# Design decisions and open issues

## Decisions
| Date | Decision | Reason |
|---|---|---|
| 2026-12-01 | Python 3.14 in project `.venv` | All required packages publish compatible wheels; no downgrade needed. |
| 2026-12-01 | Use `opencv-contrib-python` only | Required by MediaPipe 1.2.3; installing `opencv-python` as well causes cv2 conflicts. |
| 2026-12-01 | MediaPipe **Tasks API** (`FaceLandmarker`), not legacy `mp.solutions` | Legacy API removed in current MediaPipe. |
| 2026-12-01 | Face Landmarker in VIDEO mode, 1 face, 640x480 | VIDEO mode tracks between frames (faster and steadier than per-image detection); low resolution suits an 8 GB CPU-only laptop. |
| 2026-12-01 | Mirror the camera image | Preview behaves like a mirror, which is more intuitive for head-controlled cursor movement. |
| 2026-12-01 | `src/` package layout, linked into `.venv` | `import handsfree` works from scripts, tests and VS Code. Currently linked via `.venv/Lib/site-packages/handsfree_src.pth` because PyPI was unreachable; replace with `pip install -e .` when online. |

| 2026-12-01 | Head pose via OpenCV `solvePnP` on 6 landmarks (nose tip, chin, outer eye corners, mouth corners) and a generic 3-D face model | Lightweight, CPU-only, matches project brief. Generic model means a per-user resting offset; to be removed by calibration. |
| 2026-12-01 | Approximate camera intrinsics (focal = image width, no distortion) | No camera calibration needed for relative angles. Absolute angles are therefore approximate. |
| 2026-12-01 | solvePnP seeded with previous frame's pose; reset when face lost | Faster and avoids flipping between ambiguous solutions. |
| 2026-12-01 | Support both absolute (pointer) and relative (joystick) cursor modes; absolute built first | Absolute is fast and intuitive; joystick suits users with limited head range. Having both lets Phase 4 compare them. (Developer's choice.) |
| 2026-12-01 | Neutral calibration triggers automatically after ~1.5 s of steady head (std < 1°) | Target users may be unable to press keys. `C` key to restart is for a helper/developer only. |
| 2026-12-01 | Default mapping range ±20° yaw, ±15° pitch, adjustable 5–45° | Starting guess, not measured. Must be tuned per user; record each user's setting in testing. |
| 2026-12-01 | Stage 2.3 shows a virtual cursor only; real mouse control deferred to Stage 2.4 | Raw jitter (~0.38° yaw ≈ 18 px at ±20° on 1920 px) is too large for comfortable control; add smoothing, pause and emergency stop first. |
| 2026-12-01 | Smoothing: One Euro filter (Casiez et al., CHI 2012) on yaw/pitch; min_cutoff 0.8 Hz, beta 0.05 | Adaptive: strong smoothing at rest, low lag when moving. Parameters are starting values, to be tuned and reported. |
| 2026-12-01 | Real mouse starts PAUSED; enabled with F9 after calibration | Prevents unexpected cursor movement at startup. Requires a helper keypress — acceptable for the developer prototype, must be replaced by a hands-free toggle (Phase 3 gesture) before user testing. |
| 2026-12-01 | Global hotkeys via Windows `GetAsyncKeyState` (F8 recalibrate, F9 pause, F10 stop) | Work when the preview window is not focused; no extra package. Windows-only. |
| 2026-12-01 | PyAutoGUI failsafe kept on; head cursor clamped 1 px off corners | Physical-mouse-to-corner remains a helper emergency stop that head movement cannot trigger by accident. |
| 2026-12-01 | `pyautogui.PAUSE = 0` | Default 0.1 s pause after each call would cap the loop at ~10 FPS. |
| 2026-12-01 | Cursor frozen (no moves sent) when face is lost | Avoids erratic jumps when tracking fails. |
| 2026-12-01 | Landmark-to-model mapping is fixed (33/61 = image-left), independent of mirroring | MediaPipe labels points by where they appear in the image it receives. A mirror-dependent swap was tried first and gave ~180° flipped pitch/roll on live frames; synthetic tests could not catch it because they bypass MediaPipe. |

## Measurements (informal, developer only)
| Date | What | Result |
|---|---|---|
| 2026-12-01 | Stage 2.1 face preview FPS (640x480, developer's laptop) | ~30.6 FPS typical (30.0–30.9). Likely capped by the webcam's 30 FPS, not processing. Tracking and lighting OK in developer's room (subjective). |
| 2026-12-01 | Stage 2.2 resting pose, looking straight ahead (developer, uncalibrated) | Yaw +2.1°, pitch +4.8°, roll +2.0° |
| 2026-12-01 | Stage 2.2 raw jitter, holding still (1 s std, no smoothing) | Yaw 0.38°, pitch 0.12° |
| 2026-12-01 | Stage 2.3 virtual cursor (developer) | Direction correct; all corners reachable "with relative ease" at default range; mostly steady with occasional small deviations (subjective). |

## Pretrained vs project-developed
- **Pretrained (third party):** MediaPipe Face Landmarker model (`models/face_landmarker.task`).
- **Developed in this project:** everything in `src/handsfree/` (wrappers now; later head-pose mapping, calibration, smoothing, dwell click, safety controls).

## Open issues
- Head-pose sign conventions verified synthetically only; live check pending.
- Comfortable head range (yaw/pitch) not yet measured; tested in a library, so movement was limited.
- `pytest` not installed (no network on 2026-12-01). Install with `pip install pytest` and add to requirements.txt when online.
