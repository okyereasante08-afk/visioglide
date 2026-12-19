"""HandsFree main program.

Pipeline per frame:
  webcam -> landmarks -> head pose -> calibration -> smoothing -> cursor mapping
  (absolute or joystick) -> pointer assistance (attraction, post-click slow-down)
  -> real mouse -> dwell clicking (OS click, or HandsFree's own toolbar/scroll/keyboard).
Toolbar "Dictate": speak, dwell on it again, and the words are typed (offline Whisper).
Double nod (two quick nods) toggles head-scroll mode: the cursor freezes and tilting the
head up/down scrolls; double nod again to leave.

Run:  python -m handsfree.app

Global keys (work even when this window is not focused; laptop F-keys may need Fn):
    F6  or Ctrl+Alt+M   switch Absolute / Joystick mode
    F7  or Ctrl+Alt+D   dwell clicking on / off (starts OFF)
    F8  or Ctrl+Alt+C   recalibrate (also pauses the mouse)
    F9  or Ctrl+Alt+P   pause / resume real mouse control (starts PAUSED)
    F10 or Ctrl+Alt+Q   emergency stop (quit)
Moving the physical mouse pauses head control. Moving it into a screen corner stops.
Preview-window keys: C recalibrate, P pause/resume, +/- sensitivity,
                     [ / ] shorter / longer dwell time, Q/Esc quit.
"""
import time
import winsound
from collections import deque

import cv2
import numpy as np
import pyautogui

from . import config
from .calibration import NeutralCalibrator
from .camera import Camera
from .cursor_mapping import AbsoluteMapper, JoystickMapper
from .dwell import DwellClicker
from .face_tracker import FaceTracker, to_pixels
from .gestures import HeadScroll, NodDetector
from .head_pose import HeadPoseEstimator
from .mouse_control import HotKeys, MouseController, clamp_off_corners
from .pointer import PointerAssist, inside
from .scrolling import ScrollController
from .smoothing import PoseSmoother
from .speech import Dictation
from .targets import TargetProbe
from .ui import UiManager
from .ui_layout import KeyboardLogic

FONT = cv2.FONT_HERSHEY_SIMPLEX
MAP_W = 192  # width of the mini screen map drawn in the preview, pixels
WINDOW = "HandsFree (F9 / Ctrl+Alt+P pause, F10 / Ctrl+Alt+Q stop)"


def put(frame, text, row, colour=(255, 255, 0)):
    """Write one line of status text at the given row."""
    cv2.putText(frame, text, (10, 25 + 25 * row), FONT, 0.55, colour, 2)


def draw_screen_map(frame, screen, cursor, dwell_progress):
    """Mini rectangle representing the monitor, with the cursor position."""
    h, w = frame.shape[:2]
    map_h = int(MAP_W * screen[1] / screen[0])
    x0, y0 = w - MAP_W - 10, h - map_h - 10
    cv2.rectangle(frame, (x0, y0), (x0 + MAP_W, y0 + map_h), (255, 255, 255), 1)
    cv2.drawMarker(frame, (x0 + MAP_W // 2, y0 + map_h // 2), (128, 128, 128),
                   cv2.MARKER_CROSS, 10, 1)
    if cursor is not None:
        cx = x0 + int(cursor[0] / screen[0] * MAP_W)
        cy = y0 + int(cursor[1] / screen[1] * map_h)
        cv2.circle(frame, (cx, cy), 5, (0, 165, 255), -1)
        if dwell_progress > 0:
            cv2.ellipse(frame, (cx, cy), (12, 12), -90, 0, 360 * dwell_progress,
                        (0, 140, 255), 2)


def draw_calibration(frame, calibrator):
    """Instruction text and progress bar shown while calibrating."""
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


def beep():
    if config.DWELL_CLICK_SOUND:
        winsound.MessageBeep(winsound.MB_OK)


class HandsFreeApp:
    def __init__(self, ui, probe, screen_w, screen_h, dictation=None):
        self.ui, self.probe, self.dictation = ui, probe, dictation
        self._dictation_shown = None
        self.screen = (screen_w, screen_h)
        self.mappers = {"absolute": AbsoluteMapper(screen_w, screen_h),
                        "joystick": JoystickMapper(screen_w, screen_h)}
        self.mode = config.CURSOR_MODE
        self.calibrator = NeutralCalibrator()
        self.smoother = PoseSmoother()
        self.mouse = MouseController(screen_w, screen_h)
        self.hotkeys = HotKeys()
        self.dwell = DwellClicker()
        self.assist = PointerAssist()
        self.scroller = ScrollController()
        self.keys = KeyboardLogic()
        self.nod = NodDetector()
        self.head_scroll = HeadScroll()
        self.pointer_hist = deque(maxlen=120)  # (time, pointer): to undo a nod's cursor motion
        self.dwell_on = False
        self.pointer = None          # assisted cursor position (floats)
        self.last_t = None
        self.last_click_pos = None   # where the user last clicked (default scroll spot)
        self.scroll_anchor = None
        self.scroll_used_at = 0.0
        self.ignore_preview_keys_until = 0.0
        self.target_text = ""

    @property
    def mapper(self):
        return self.mappers[self.mode]

    # ----- state changes -----
    def dictation_state(self):
        return self.dictation.state if self.dictation else "error"

    def refresh_toolbar(self):
        self._dictation_shown = self.dictation_state()
        self.ui.update_toolbar(self.mapper.name, self.head_scroll.active, self._dictation_shown)

    def toggle_dictation(self, now):
        state = self.dictation_state()
        if state == "recording":
            self.dictation.stop()
            print("Dictation: transcribing...")
        elif state == "ready":
            if self.dictation.start(now):
                print("Dictation: listening (dwell on the button again to stop)")
        else:
            print(f"Dictation not available right now ({state}).")
        self.refresh_toolbar()

    def step_dictation(self, now):
        if self.dictation is None:
            return
        text = self.dictation.poll(now)
        if text:
            self.ignore_preview_keys_until = now + 1.0
            pyautogui.write(text)
            print(f"Dictation typed: {text!r}")
        if self.calibrator.done and self.dictation.state != self._dictation_shown:
            self.refresh_toolbar()

    def stop_head_scroll(self, reason):
        if self.head_scroll.active:
            self.head_scroll.stop()
            self.dwell.reset()
            print(f"Head scroll OFF ({reason})")
            if self.calibrator.done:
                self.refresh_toolbar()

    def start_head_scroll(self):
        """Freeze the cursor where it was before the nods and scroll with head tilt."""
        anchor = self.pointer
        cutoff = (self.nod.gesture_start or 0.0) - 0.1
        for t, pos in reversed(self.pointer_hist):
            if t <= cutoff:
                anchor = pos
                break
        if anchor is None:
            return
        if self.ui.scroll.visible:
            self.close_scroll()
        else:
            self.scroller.stop()
        self.pointer = anchor
        cursor = clamp_off_corners(int(round(anchor[0])), int(round(anchor[1])), *self.screen)
        self.head_scroll.start(cursor, self.nod.baseline)
        self.dwell.reset()
        beep()
        print(f"Head scroll ON at {cursor}: tilt up/down to scroll, double nod to stop")
        self.refresh_toolbar()

    def step_head_scroll(self, s_pitch, now):
        dt = min(now - self.last_t, 0.1) if self.last_t else 1 / 30
        self.last_t = now
        n = self.head_scroll.notches(s_pitch, dt)
        if n:
            self.mouse.scroll_at(n * config.SCROLL_DELTA, *self.head_scroll.anchor)
        return self.head_scroll.anchor

    def recalibrate(self):
        self.stop_head_scroll("recalibrate")
        self.nod.reset()
        self.calibrator.reset()
        self.smoother.reset()
        self.dwell.reset()
        self.scroller.stop()
        self.mouse.enabled = False

    def toggle_pause(self):
        if not self.calibrator.done:
            print("Pause/resume ignored: not calibrated yet.")
            return
        self.mouse.enabled = not self.mouse.enabled
        self.stop_head_scroll("paused")
        self.dwell.reset()  # resuming over a button must not click it
        self.scroller.stop()
        self.pointer = None  # restart from wherever the real cursor is
        print("Mouse control", "ACTIVE" if self.mouse.enabled else "PAUSED")

    def toggle_dwell(self):
        self.dwell_on = not self.dwell_on
        self.dwell.reset()
        print("Dwell clicking", "ON" if self.dwell_on else "OFF")

    def toggle_mode(self):
        self.mode = "joystick" if self.mode == "absolute" else "absolute"
        self.dwell.reset()
        print("Cursor mode:", self.mapper.name)
        if self.calibrator.done:
            self.refresh_toolbar()

    # ----- scroll pop-up -----
    def open_scroll(self, anchor, now):
        self.scroll_anchor = anchor
        self.scroll_used_at = now
        self.ui.show_scroll(anchor)
        self.refresh_toolbar()

    def close_scroll(self):
        self.scroller.stop()
        self.ui.set_scroll_direction(0)
        self.ui.scroll.hide()
        self.refresh_toolbar()

    # ----- HandsFree's own buttons -----
    def on_panel(self, hit, now):
        if hit.panel == "toolbar":
            if hit.button == "scroll":
                if self.ui.scroll.visible:
                    self.close_scroll()
                else:
                    centre = (self.screen[0] // 2, self.screen[1] // 2)
                    self.open_scroll(self.last_click_pos or centre, now)
            elif hit.button == "keyboard":
                if self.ui.keyboard.visible:
                    self.ui.keyboard.hide()
                else:
                    self.ui.show_keyboard()
                self.refresh_toolbar()
            elif hit.button == "mode":
                self.toggle_mode()
            elif hit.button == "dictate":
                self.toggle_dictation(now)
        elif hit.panel == "scroll":
            self.scroll_used_at = now
            if hit.button == "stop":
                self.close_scroll()
            else:
                self.scroller.start(+1 if hit.button == "up" else -1, now)
                self.ui.set_scroll_direction(self.scroller.direction)
        elif hit.panel == "keyboard":
            self.on_key(hit.button, now)

    def on_key(self, key_id, now):
        action = self.keys.press(key_id)
        # Our typing may land in the preview window if it has focus; don't treat it as
        # a preview command (e.g. typing "q" must not quit).
        self.ignore_preview_keys_until = now + 0.5
        if action[0] == "write":
            pyautogui.write(action[1])
        elif action[0] == "press":
            pyautogui.press(action[1])
        elif action[0] == "hide":
            self.ui.keyboard.hide()
            self.refresh_toolbar()
        elif action[0] == "move":
            self.ui.move_keyboard()
        self.ui.set_keyboard_shift(self.keys.shift)

    # ----- per-frame pointer pipeline -----
    def step_pointer(self, s_yaw, s_pitch, now):
        """Map head pose to an assisted cursor position. Returns (cursor, looking_away)."""
        neutral = self.calibrator.neutral
        dt = min(now - self.last_t, 0.1) if self.last_t else 1 / 30
        self.last_t = now
        if self.pointer is None:
            self.pointer = tuple(float(v) for v in (pyautogui.position() if self.mouse.enabled
                                                    else (self.screen[0] / 2, self.screen[1] / 2)))
        looking_away = self.mapper.is_looking_away(s_yaw, s_pitch, neutral)
        if self.mapper.stateful and looking_away:
            target = self.pointer  # joystick: freeze instead of racing to the edge
        else:
            target = self.mapper.target(s_yaw, s_pitch, neutral, self.pointer, dt)

        # Attraction target: our own button first, otherwise the element Windows reports.
        own = self.ui.hit(self.pointer)
        rect, found = (own.rect, None) if own else (None, self.probe.latest())
        if found is not None and found.kind == "click":
            rect = found.rect
        self.target_text = (f"{own.panel}:{own.button}" if own else
                            f"{found.role} '{found.name}'" if found else "")
        self.probe.set_point(self.pointer)

        out = self.assist.apply(target, self.pointer, now, dt, rect, self.mapper.stateful)
        out = (min(max(out[0], 0.0), self.screen[0] - 1.0), min(max(out[1], 0.0),
                                                              self.screen[1] - 1.0))
        self.pointer = out
        self.pointer_hist.append((now, out))
        cursor = clamp_off_corners(int(round(out[0])), int(round(out[1])), *self.screen)
        return cursor, looking_away

    def step_dwell(self, cursor, looking_away, now):
        """Dwell countdown and click. Returns progress 0..1 for the feedback ring."""
        hit = self.ui.hit(cursor)
        self.ui.set_hover(hit if self.mouse.enabled else None)
        if not (self.mouse.enabled and self.dwell_on and not looking_away):
            self.dwell.reset()
            return 0.0
        key_time = config.KEY_DWELL_TIME_S if hit and hit.panel == "keyboard" else None
        progress, click = self.dwell.update(cursor, now, key_time)
        if click:
            self.assist.note_click(now)
            found = self.probe.latest()
            if hit:
                self.on_panel(hit, now)
            elif found and found.kind == "scroll" and inside(cursor, found.rect, 5):
                self.open_scroll(cursor, now)          # dwell on a scrollbar opens the pop-up
            elif self.mouse.click():
                self.last_click_pos = cursor
                print(f"Dwell click at {cursor}")
            beep()
        return progress

    def step_scroll(self, now):
        notches = self.scroller.tick(now)
        if notches and self.scroll_anchor:
            self.mouse.scroll_at(notches * config.SCROLL_DELTA, *self.scroll_anchor)
            self.scroll_used_at = now
        if (self.ui.scroll.visible and not self.scroller.active
                and now - self.scroll_used_at > config.SCROLL_POPUP_TIMEOUT_S):
            self.close_scroll()

    # ----- main loop -----
    def handle_hotkeys(self):
        pressed = self.hotkeys.poll()
        for action in pressed:
            print(f"Hotkey: {action}")
        if "recalibrate" in pressed:
            self.recalibrate()
        if "pause" in pressed:
            self.toggle_pause()
        if "dwell" in pressed:
            self.toggle_dwell()
        if "mode" in pressed:
            self.toggle_mode()
        return "stop" not in pressed

    def handle_preview_key(self, key, now):
        if key == 255 or now < self.ignore_preview_keys_until:
            return True
        if key in (ord("q"), 27):
            return False
        mapper = self.mapper
        actions = {ord("c"): self.recalibrate, ord("p"): self.toggle_pause,
                   ord("+"): lambda: mapper.scale_sensitivity(1.25),
                   ord("="): lambda: mapper.scale_sensitivity(1.25),
                   ord("-"): lambda: mapper.scale_sensitivity(0.8),
                   ord("_"): lambda: mapper.scale_sensitivity(0.8),
                   ord("["): lambda: self.dwell.change_time(-0.1),
                   ord("]"): lambda: self.dwell.change_time(0.1)}
        if key in actions:
            actions[key]()
        return True

    def run(self):
        fps, last = 0.0, time.perf_counter()
        pose_est = None
        raw_hist, smooth_hist = deque(maxlen=30), deque(maxlen=30)
        with Camera() as cam, FaceTracker() as tracker:
            while True:
                if not self.handle_hotkeys():
                    print("Emergency stop.")
                    break
                frame = cam.read()
                if frame is None:
                    print("Frame read failed; stopping.")
                    break
                now = time.perf_counter()
                h, w = frame.shape[:2]
                pose_est = pose_est or HeadPoseEstimator(w, h)
                landmarks = tracker.process(frame)
                cursor, progress = None, 0.0

                pose = pose_est.estimate(landmarks) if landmarks is not None else None
                if pose is not None:
                    for x, y in to_pixels(landmarks, w, h):
                        cv2.circle(frame, (int(x), int(y)), 1, (0, 255, 0), -1)
                    cv2.line(frame, *pose_est.nose_direction(), (255, 0, 255), 2)
                    yaw, pitch, roll = pose
                    s_yaw, s_pitch = self.smoother(yaw, pitch, now)
                    raw_hist.append((yaw, pitch))
                    smooth_hist.append((s_yaw, s_pitch))
                    put(frame, f"Yaw {yaw:+6.1f}  Pitch {pitch:+6.1f}  Roll {roll:+6.1f}", 1)
                    put(frame, "Jitter: " + jitter_text("raw", raw_hist) + " | "
                        + jitter_text("smooth", smooth_hist), 2)

                    if not self.calibrator.done:
                        if self.calibrator.update(yaw, pitch):
                            print(f"Calibrated neutral: yaw {self.calibrator.neutral[0]:+.1f}, "
                                  f"pitch {self.calibrator.neutral[1]:+.1f}. Press F9 to start.")
                            self.ui.show_toolbar(self.mapper.name, self.dictation_state())
                    else:
                        try:
                            if (config.NOD_SCROLL_ENABLED and self.nod.update(pitch, now)
                                    and self.mouse.enabled):
                                if self.head_scroll.active:
                                    self.stop_head_scroll("double nod")
                                else:
                                    self.start_head_scroll()
                            if self.head_scroll.active:
                                cursor = self.step_head_scroll(s_pitch, now)
                                looking_away = True  # no dwell clicks while head-scrolling
                            else:
                                cursor, looking_away = self.step_pointer(s_yaw, s_pitch, now)
                            if not self.mouse.move(*cursor):
                                print("Physical mouse used: head control PAUSED (F9 to resume).")
                                self.stop_head_scroll("physical mouse")
                                self.dwell.reset()
                                self.scroller.stop()
                                self.pointer = None
                            progress = self.step_dwell(cursor, looking_away, now)
                            self.step_scroll(now)
                        except pyautogui.FailSafeException:
                            print("Failsafe: physical mouse moved to a screen corner. Stopping.")
                            break
                else:
                    # Face lost: freeze the cursor, cancel dwell, stop scrolling.
                    self.stop_head_scroll("face lost")
                    self.nod.reset()
                    pose_est.reset()
                    self.smoother.reset()
                    self.dwell.reset()
                    self.scroller.stop()
                    raw_hist.clear()
                    smooth_hist.clear()
                    put(frame, "NO FACE - cursor frozen", 1, (0, 0, 255))

                self.step_dictation(now)

                # --- feedback ---
                if progress > 0:
                    self.ui.ring.show(*cursor, progress)
                else:
                    self.ui.ring.clear()
                if self.calibrator.done:
                    state, colour = (("MOUSE ACTIVE (F9 pause)", (0, 0, 255)) if self.mouse.enabled
                                     else ("MOUSE PAUSED (F9 start)", (0, 255, 0)))
                    put(frame, f"{state}  |  Mode: {self.mapper.name} (F6)", 3, colour)
                    put(frame, f"Range +/-{self.mapper.yaw_range:.0f} x "
                               f"+/-{self.mapper.pitch_range:.0f} deg (+/-)", 4)
                    put(frame, f"Dwell {'ON' if self.dwell_on else 'OFF'} (F7) "
                               f"{self.dwell.dwell_time:.1f} s ([ ])"
                               + ("  SLOW" if self.assist.slowed(now) else ""), 5,
                        (0, 140, 255) if self.dwell_on else (200, 200, 200))
                    if self.head_scroll.active:
                        put(frame, "HEAD SCROLL: tilt up/down, double nod to stop", 6,
                            (0, 200, 255))
                    elif self.target_text:
                        put(frame, f"Target: {self.target_text}", 6, (255, 255, 255))
                else:
                    draw_calibration(frame, self.calibrator)
                draw_screen_map(frame, self.screen, cursor, progress)

                fps = 0.9 * fps + 0.1 * (1.0 / max(now - last, 1e-6))
                last = now
                put(frame, f"FPS: {fps:.1f}", 0)
                cv2.imshow(WINDOW, frame)
                self.ui.update()
                if not self.handle_preview_key(cv2.waitKey(1) & 0xFF, now):
                    break


def run():
    screen_w, screen_h = pyautogui.size()
    ui = UiManager(screen_w, screen_h)
    probe = TargetProbe()
    dictation = Dictation()  # loads the speech model in the background
    try:
        HandsFreeApp(ui, probe, screen_w, screen_h, dictation).run()
    finally:
        dictation.close()
        probe.close()
        ui.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run()
