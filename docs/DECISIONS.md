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

## Pretrained vs project-developed
- **Pretrained (third party):** MediaPipe Face Landmarker model (`models/face_landmarker.task`).
- **Developed in this project:** everything in `src/handsfree/` (wrappers now; later head-pose mapping, calibration, smoothing, dwell click, safety controls).

## Open issues
- Real-time FPS on the target laptop not yet measured.
- `pytest` not installed (no network on 2026-12-01). Install with `pip install pytest` and add to requirements.txt when online.
