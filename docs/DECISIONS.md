# Design decisions and open issues

## Decisions
| Date | Decision | Reason |
|---|---|---|
| 2026-12-01 | Python 3.14 in project `.venv` | All required packages publish compatible wheels; no downgrade needed. |
| 2026-12-01 | Use `opencv-contrib-python` only | Required by MediaPipe 1.2.3; installing `opencv-python` as well causes cv2 conflicts. |
| 2026-12-01 | MediaPipe **Tasks API** (`FaceLandmarker`), not legacy `mp.solutions` | Legacy API removed in current MediaPipe. |
| 2026-12-01 | Face Landmarker in VIDEO mode, 1 face, 640x480 | VIDEO mode tracks between frames (faster and steadier than per-image detection); low resolution suits an 8 GB CPU-only laptop. |
| 2026-12-01 | Mirror the camera image | Preview behaves like a mirror, which is more intuitive for head-controlled cursor movement. |
| 2026-12-01 | `src/` package layout, linked into `.venv` | `import handsfree` works from scripts, tests and VS Code. Linked via `.venv/Lib/site-packages/handsfree_src.pth` (set up while PyPI was unreachable; works the same as an editable install). |
| 2026-12-16 | Added `comtypes` (UI Automation access) and `pytest` (test runner) | Both small and pure Python. Run tests with `python -m pytest`. |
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
| 2026-12-02 | Default range raised to ±25° yaw, ±19° pitch | Developer found ±20/±15 slightly too fast. |
| 2026-12-02 | Every hotkey also has a Ctrl+Alt chord (C recalibrate, P pause, Q stop) | Pause appeared not to work; laptop F-keys often send media/brightness codes unless Fn is held. |
| 2026-12-02 | Physical-mouse takeover: real mouse >30 px from last commanded position pauses head control | Lets a helper (or the user) take over instantly without the head cursor fighting back. |
| 2026-12-02 | Dwell click: rest within 35 px for 1.0 s (adjustable 0.3–3.0 s) → left click | Starting values only; dwell time must be tuned per user and is not assumed suitable for everyone. |
| 2026-12-02 | Dwell must be re-armed by moving away (after each click, start, resume, recalibrate, face loss) | Prevents repeat clicks and surprise clicks when resuming over a button ("Midas touch"). |
| 2026-12-02 | Dwell starts OFF; toggled with F7 / Ctrl+Alt+D | Unintended clicks are more harmful than unintended movement. Still needs a hands-free toggle before user testing. |
| 2026-12-02 | No dwell when head is turned beyond 1.3× the mapping range | Looking away pins the cursor at a screen edge; without this it would click the taskbar. |
| 2026-12-02 | On-screen countdown ring: tkinter, always-on-top, click-through window; plus system sound on click | The user watches the screen, not the preview, so feedback must be at the cursor. Window never hidden/shown (only redrawn) to avoid stealing focus. |
| 2026-12-16 | Joystick mode: dead zone 4°, full speed (1000 px/s) at 15° yaw / 12° pitch, exponent 1.7; switch with F6 / Ctrl+Alt+M or toolbar | Needs only small head movements. Exponent >1 gives slow, precise motion for small tilts. Cursor freezes when turned beyond 2× range (looking away). Starting values. |
| 2026-12-16 | Post-click slow-down: speed capped at 250 px/s for 1.2 s after any click | Requested by developer; helps settle on the next nearby target (e.g. next key) without overshoot. |
| 2026-12-16 | Target attraction via Windows UI Automation (buttons, tabs, list items/desktop icons, links, menu items, edits, etc. ≤700×200 px), plus HandsFree's own buttons | Requested by developer (supersedes the deferred "slow over icons" item). Absolute mode pulls the cursor 50% toward the target centre, which also halves motion over targets; joystick mode drifts toward the centre gradually. UIA lookups (6–60 ms) run in a background thread at 12 Hz. |
| 2026-12-16 | Process set to per-monitor DPI aware at package import | Developer's display is scaled to 125%; without this UI Automation reported 1536×864 coordinates while PyAutoGUI used 1920×1080. |
| 2026-12-16 | Dwell toolbar (right edge: Scroll, Keyboard, Mode) and all panels operated by internal hit-testing, not real clicks | Panels are click-through and never take focus, so keystrokes and scrolling go to the user's app. |
| 2026-12-16 | Scroll pop-up (Up / Stop / Down): continuous scrolling, one wheel notch per 0.12 s, until Stop; opens from toolbar (at last click point, else screen centre) or by dwelling on a detected scrollbar | Requested by developer. Wheel events are sent at the anchor point (cursor jumps there and back within one call) so reading elsewhere does not change what scrolls. Stops on pause, face loss and recalibration; pop-up closes after 15 s unused. |
| 2026-12-16 | On-screen keyboard: 5 rows, 11 units wide (max 1500 px), 72 px keys, one-shot Shift, Move (top/bottom), Hide; key dwell 0.8 s | Requested by developer. Large keys for head pointing. Preview-window shortcut keys are ignored for 0.5 s after each virtual key, so typing "q" into a focused preview cannot quit the app. |
| 2026-12-19 | Dwell time default 1.0 s → 0.5 s; keyboard keys now use the same dwell time (`KEY_DWELL_TIME_S = None`) | Developer's live test: dwell clicks reliably but 1.0 s felt too slow. 0.5 s is a trial value; shorter dwell raises the risk of unintended clicks. |
| 2026-12-19 | Dwell 0.7 s, keyboard keys 0.85 s (after 0.5 s trial) | Developer re-test: 0.5 s was far too fast for both clicking and typing. |
| 2026-12-19 | Absolute range 25/19° → 28/21°; joystick dead zone 4→3°, max speed 1000→1400 px/s, exponent 1.7→1.5 | Developer: absolute still too fast, joystick too slow and clunky. Trial values; the right setting likely differs per user. |
| 2026-12-19 | Dictation with faster-whisper `base.en` (int8, CPU, offline after a one-time ~145 MB download) + `sounddevice` for the microphone; toolbar "Dictate" button: dwell to start, dwell again to stop and type (auto-stop at 30 s) | Developer chose Whisper over Windows Voice Typing (offline, no account). Test with Windows text-to-speech audio: 8.1 s of speech transcribed in 2.8 s, word-perfect. Accuracy for Ghanaian-accented English untested; English only. |
| 2026-12-19 | Eye-tracker side test (`experiments/eye_tracker.py`, `src/handsfree/gaze.py`): iris position relative to the eye corners, 9-point calibration, 2nd-order polynomial (ridge), 4-point validation | Developer's experiment, separate from the main app. Uses 1280×720 (iris is ~10 px wide at 640×480); camera gives ~15 FPS at 720p. Head must stay still after calibrating. |
| 2026-12-19 | Fixed: toolbar, scroll pop-up and keyboard were never visible | Two bugs: (1) layered windows are not drawn until `SetLayeredWindowAttributes` is called (now alpha 235); (2) Tk dropped a geometry call made while a previous one was pending, leaving panels off-screen (now flushed with `update_idletasks`). The 2026-12-16 smoke test only checked hit-testing and click-through, not visibility; the check now samples screen pixels. |
| 2026-12-19 | Title-bar button fallback for attraction | Apps that draw their own title bar (VS Code, Chrome) report a large pane at Minimize/Maximize/Close. Within 80 px of a window's top edge, caption buttons are found by name (cached 3 s per window). |
| 2026-12-19 | Head-scroll mode toggled by a double nod (developer's proposal) | Two quick nods (≥7° pitch, each returning within 0.8 s, same direction, within 2 s) toggle it. The cursor returns to where it was before the nods and freezes; tilt up/down from the resting pitch scrolls (dead zone 4°, up to 10 notches/s at 15°). No dwell clicks while active. Ends on double nod, pause, face loss, recalibration or physical mouse. A slow-moving baseline means ordinary looking up/down does not count. The scroll pop-up is kept as an alternative. |
| 2026-12-01 | Landmark-to-model mapping is fixed (33/61 = image-left), independent of mirroring | MediaPipe labels points by where they appear in the image it receives. A mirror-dependent swap was tried first and gave ~180° flipped pitch/roll on live frames; synthetic tests could not catch it because they bypass MediaPipe. |

## Measurements (informal, developer only)
| Date | What | Result |
|---|---|---|
| 2026-12-01 | Stage 2.1 face preview FPS (640x480, developer's laptop) | ~30.6 FPS typical (30.0–30.9). Likely capped by the webcam's 30 FPS, not processing. Tracking and lighting OK in developer's room (subjective). |
| 2026-12-01 | Stage 2.2 resting pose, looking straight ahead (developer, uncalibrated) | Yaw +2.1°, pitch +4.8°, roll +2.0° |
| 2026-12-01 | Stage 2.2 raw jitter, holding still (1 s std, no smoothing) | Yaw 0.38°, pitch 0.12° |
| 2026-12-02 | Stage 2.4 jitter readout, holding still (developer, min_cutoff 0.8, beta 0.05) | Raw yaw 0.06° / pitch 0.12°; smoothed yaw 0.25° / pitch 0.03°. The 1 s std includes slow drift and filter catch-up, so it is not a clean jitter measure; proper protocol needed for Phase 4. Cursor felt slightly laggy and floaty; pointing at icons possible. Developer then set beta 0.20. |
| 2026-12-02 | Stage 2.4 safety checks (developer) | Ctrl+Alt+P and Fn+F9 both pause; physical-mouse takeover pauses and prints message; ±25°/±19° range "feels way better". |
| 2026-12-01 | Stage 2.3 virtual cursor (developer) | Direction correct; all corners reachable "with relative ease" at default range; mostly steady with occasional small deviations (subjective). |

## Pretrained vs project-developed
- **Pretrained (third party):** MediaPipe Face Landmarker model (`models/face_landmarker.task`, incl. iris landmarks); Whisper `base.en` speech model (via faster-whisper).
- **Third-party algorithms used, not developed here:** One Euro filter (Casiez et al., 2012), OpenCV solvePnP, Windows UI Automation (element lookup).
- **Developed in this project:** everything in `src/handsfree/`: head-pose mapping, calibration, absolute and joystick mapping, pointer assistance (attraction, post-click slow-down), dwell clicking, safety controls, scroll pop-up, on-screen keyboard, double-nod detector and head-scroll mode, gaze features and calibration (experimental).

## Open issues
- Comfortable head range (yaw/pitch) not yet measured; tested in a library, so movement was limited.
- 2026-12-19 re-test (developer): toolbar, keyboard, scroll pop-up, double-nod scrolling and hover attraction all work. Speed and dwell settings still being tuned.
- Dictation: live microphone test pending; accuracy with Ghanaian accents, noisy rooms and dysarthric speech (some users may have it) unknown. Model load takes several seconds at start-up.
- Eye tracker: accuracy not yet measured live (the validation step prints it).
- Double-nod thresholds (7°, 0.8 s, 2 s) are tested only on synthetic pitch traces; false triggers and misses need live testing, and some users may not be able to nod at all (the pop-up stays as an alternative).
- Nodding to LEAVE head-scroll mode scrolls a little while nodding.
- Attraction depends on apps exposing UI Automation info; some apps/games/web content may expose little. Wide text fields (>700 px) are deliberately not attraction targets.
- Scrolling moves the cursor to the anchor and back for each notch; check for visible flicker or apps that ignore synthetic wheel input.
- Pause/resume, dwell on/off and mode still need a helper keypress; a hands-free toggle is needed before user testing (Phase 3 gesture).
