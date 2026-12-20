# VisioGlide

Hands-free computer control for Windows using a standard laptop webcam: move the cursor
with your head, click by resting the cursor on a target, scroll with a head nod, and type
with an on-screen keyboard or your voice.

Undergraduate project (CENG 291): *Design and Development of a Low-Cost Hands-Free Computer
Control System Using Head Tracking and Facial Gesture Recognition for Persons with
Upper-Limb Motor Impairments in Ghana.*

> **Status: research prototype.** It has been tested only by the developer, not yet with
> intended users. No claims are made about its effectiveness as an assistive technology.

## Features

- **Head-controlled cursor** in two modes: *Absolute* (the head points like a laser
  pointer) and *Joystick* (tilting the head moves the cursor; facing forward stops it).
- **Automatic calibration:** look at the screen centre for about 1.5 s.
- **Dwell clicking:** hold the cursor still to click (0.7 s by default), with a countdown ring.
- **Pointer assistance:** the cursor is pulled toward buttons, tabs, icons and links, and
  slows briefly after each click.
- **Dwell toolbar** at the screen edge: Scroll, Keyboard, Dictate and Mode.
- **Head scrolling:** nod twice, then tilt the head up or down to scroll; nod twice to stop.
  A scroll pop-up (Up / Stop / Down) is also available.
- **On-screen keyboard** with large keys operated by dwell.
- **Dictation:** offline speech-to-text that types into the active app.
- **Safety controls:** starts paused; global pause and emergency-stop hotkeys; head control
  pauses when the physical mouse is used; the cursor freezes when the face is lost.
- **Experimental eye tracker** (separate script, see below).

Everything runs locally on the CPU. No GPU, internet connection (after first setup) or
paid service is needed.

## Requirements

- Windows 10 or 11 (uses Windows-specific APIs)
- Python 3.12 or newer (developed on 3.14)
- A webcam; a microphone for dictation
- About 8 GB RAM is enough

## Setup

```powershell
git clone https://github.com/okyereasante08-afk/visioglide.git
cd visioglide
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```

The face model is included in `models/`. The speech model (~145 MB) downloads
automatically the first time the app starts.

## Running

```powershell
.\.venv\Scripts\python.exe -m handsfree.app
```

1. Look at the centre of the screen and hold still until calibration finishes.
2. Press **Ctrl+Alt+P** (or F9) to give the head control of the mouse.
3. Press **Ctrl+Alt+D** (or F7) to turn on dwell clicking.

| Action | Hotkey |
| --- | --- |
| Switch Absolute / Joystick mode | Ctrl+Alt+M or F6 |
| Dwell clicking on / off | Ctrl+Alt+D or F7 |
| Recalibrate | Ctrl+Alt+C or F8 |
| Pause / resume mouse control | Ctrl+Alt+P or F9 |
| Emergency stop (quit) | Ctrl+Alt+Q or F10 |

Moving the physical mouse pauses head control; moving it into a screen corner stops the
app. All speeds, ranges and dwell times are adjustable in
[`src/handsfree/config.py`](src/handsfree/config.py).

### Eye-tracker experiment

```powershell
.\.venv\Scripts\python.exe experiments\eye_tracker.py
```

A 9-point calibration, then a dot follows your gaze. Its accuracy is printed after a
4-point validation. Keep your head still.

## How it works

Webcam → face landmarks (MediaPipe) → head pose (OpenCV solvePnP) → calibration and
smoothing (One Euro filter) → cursor mapping → pointer assistance → dwell clicking and
on-screen controls → mouse and keyboard events (PyAutoGUI).

| Part | Source |
| --- | --- |
| Face landmark detection | Pretrained: [MediaPipe Face Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker) (Google, Apache 2.0) |
| Speech recognition | Pretrained: [Whisper](https://github.com/openai/whisper) `base.en` via [faster-whisper](https://github.com/SYSTRAN/faster-whisper) |
| Head-pose solver, smoothing, UI element lookup | Standard algorithms: OpenCV solvePnP, One Euro filter (Casiez, Roussel & Vogel, CHI 2012), Windows UI Automation |
| Calibration, cursor mapping, dwell clicking, pointer assistance, nod detection, head scrolling, toolbar, keyboard, safety controls | Developed in this project |

Design decisions, informal measurements and open issues are logged in
[`docs/DECISIONS.md`](docs/DECISIONS.md).

## Project structure

```
src/handsfree/      application package (app.py is the entry point)
experiments/        side experiments (eye tracker)
tests/              unit tests
models/             MediaPipe face landmark model
docs/               design decisions and open issues
```

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Limitations

- Some controls (pause, dwell on/off, mode) still need a keypress; hands-free toggles via
  facial gestures are planned.
- Default settings were tuned on one person; users will likely need different values.
- Dwell clicking and head movement do not suit every user.
- Target attraction only works in apps that expose Windows UI Automation information.
- Dictation is English-only, and its accuracy with Ghanaian accents or impaired speech has
  not been tested.

## License

[MIT](LICENSE). The bundled MediaPipe model in `models/` is distributed by Google under
the Apache License 2.0.
