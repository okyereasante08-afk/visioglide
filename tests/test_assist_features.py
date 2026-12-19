"""Tests for joystick mode, pointer assistance, scrolling, target classification and
panel layouts. No webcam, windows, real clicks or keystrokes."""
import math

from handsfree.cursor_mapping import JoystickMapper
from handsfree.dwell import DwellClicker
from handsfree.mouse_control import MouseController
from handsfree.pointer import PointerAssist, inside
from handsfree.scrolling import ScrollController
from handsfree.targets import classify
from handsfree.ui_layout import (KEY_ROWS, ROW_UNITS, KeyboardLogic, keyboard_layout,
                                 place_centred, scroll_layout, toolbar_layout)

N = (0.0, 0.0)  # neutral pose


# --- Joystick ---
def joy():
    return JoystickMapper(1920, 1080, yaw_range=15, pitch_range=12, deadzone=4,
                          max_speed=1000, exponent=1.7)


def test_joystick_deadzone_holds_still():
    assert joy().target(3.5, -3.5, N, (500.0, 500.0), 1 / 30) == (500.0, 500.0)


def test_joystick_direction_and_speed_grow_with_tilt():
    j = joy()
    vx_small, _ = j.velocity(6, 0, N)
    vx_big, _ = j.velocity(12, 0, N)
    assert 0 < vx_small < vx_big < 1000
    assert j.velocity(30, 0, N)[0] == 1000            # capped at max speed
    assert j.velocity(-8, 0, N)[0] < 0                # turn left -> move left
    assert j.velocity(0, 8, N)[1] < 0                 # look up -> move up (smaller y)


def test_joystick_integrates_and_clips():
    j = joy()
    x, y = j.target(30, 0, N, (1900.0, 500.0), 1.0)    # 1000 px/s for 1 s from x=1900
    assert x == 1919.0 and y == 500.0


def test_joystick_slow_tilt_moves_subpixel_but_accumulates():
    j, pos = joy(), (500.0, 500.0)
    for _ in range(30):
        pos = j.target(4.5, 0, N, pos, 1 / 30)
    assert 500.0 < pos[0] < 510.0                     # slow, precise drift


# --- Pointer assistance ---
def test_post_click_speed_cap():
    a = PointerAssist(slow_s=1.0, slow_speed=300)
    a.note_click(0.0)
    x, y = a.apply((1000, 500), (500, 500), now=0.5, dt=0.1)
    assert math.isclose(x, 530) and y == 500          # 300 px/s * 0.1 s
    x, _ = a.apply((1000, 500), (500, 500), now=1.5, dt=0.1)
    assert x == 1000                                  # slow-down expired


def test_absolute_attraction_pulls_halfway_to_centre():
    a = PointerAssist(strength=0.5, margin=20)
    rect = (100, 100, 200, 140)                       # centre (150, 120)
    assert a.apply((110, 105), None, 0, 1 / 30, rect) == (130, 112.5)
    assert a.apply((400, 400), None, 0, 1 / 30, rect) == (400, 400)   # far away: no pull


def test_attraction_margin():
    a = PointerAssist(strength=0.5, margin=20)
    assert a.apply((215, 120), None, 0, 1 / 30, (100, 100, 200, 140))[0] < 215
    assert a.apply((225, 120), None, 0, 1 / 30, (100, 100, 200, 140))[0] == 225


def test_joystick_attraction_is_gradual():
    a = PointerAssist(rate=4.0)
    x, _ = a.apply((110, 120), None, 0, 1 / 30, (100, 100, 200, 140), stateful=True)
    assert 110 < x < 115                              # small step toward centre per frame


def test_inside():
    assert inside((5, 5), (0, 0, 10, 10)) and not inside((15, 5), (0, 0, 10, 10))


# --- Dwell override ---
def test_dwell_time_override_for_keys():
    d = DwellClicker(dwell_time=1.0)
    d.update((0, 0), 0.0)
    d.update((500, 500), 0.0)                         # moved: armed
    progress, click = d.update((500, 500), 0.5, dwell_time=0.5)
    assert click and progress == 1.0


# --- Scrolling ---
def test_scroll_ticks_at_interval_and_stops():
    s = ScrollController(interval=0.1)
    assert s.tick(0.0) == 0
    s.start(+1, 0.0)
    assert s.tick(0.0) == 1
    assert s.tick(0.05) == 0
    assert s.tick(0.1) == 1
    s.start(-1, 1.0)
    assert s.tick(1.0) == -1
    s.stop()
    assert s.tick(5.0) == 0 and not s.active


def test_scroll_no_burst_after_stall():
    s = ScrollController(interval=0.1, max_burst=3)
    s.start(1, 0.0)
    assert s.tick(10.0) == 3                          # 10 s stall: at most 3 notches


def test_scroll_at_restores_cursor():
    events = []
    pos = {"p": (300, 300)}
    mc = MouseController(1920, 1080, get_pos=lambda: pos["p"],
                         move_to=lambda x, y: events.append(("move", x, y)),
                         click=lambda: None, wheel=lambda d: events.append(("wheel", d)))
    assert mc.scroll_at(120, 800, 600) is False and events == []   # paused: nothing
    mc.enabled = True
    mc.scroll_at(-120, 800, 600)
    assert events == [("move", 800, 600), ("wheel", -120), ("move", 300, 300)]


# --- Target classification ---
def test_classify_targets():
    assert classify(50019, (0, 0, 120, 30)) == ("click", "tab")
    assert classify(50007, (0, 0, 80, 90)) == ("click", "listitem")      # desktop icon
    assert classify(50000, (0, 0, 1500, 900)) is None                    # too big
    assert classify(50014, (0, 0, 15, 900)) == ("scroll", "scrollbar")   # tall is fine
    assert classify(50033, (0, 0, 100, 100)) is None                     # plain pane
    assert classify(50000, (10, 10, 10, 20)) is None                     # zero width


# --- Panels ---
def test_keyboard_rows_fit_width_and_do_not_overlap():
    for row in KEY_ROWS:
        assert sum(u for _, u in row) == ROW_UNITS
    buttons, w, h = keyboard_layout(1500, 72)
    assert len(buttons) == sum(len(r) for r in KEY_ROWS)
    assert all(0 <= l < r <= w and 0 <= t < b <= h for _, _, (l, t, r, b) in buttons)
    by_row = {}
    for _, _, rect in buttons:
        by_row.setdefault(rect[1], []).append(rect)
    for rects in by_row.values():
        rects.sort()
        assert all(a[2] <= b[0] for a, b in zip(rects, rects[1:]))


def test_keyboard_shift_labels():
    labels = {bid: label for bid, label, _ in keyboard_layout(1500, 72, shift=True)[0]}
    assert labels["q"] == "Q" and labels["1"] == "1" and labels["Space"] == "Space"


def test_keyboard_logic():
    k = KeyboardLogic()
    assert k.press("a") == ("write", "a")
    assert k.press("Shift") == ("shift",)
    assert k.press("b") == ("write", "B")
    assert k.press("c") == ("write", "c")             # shift applies to one letter only
    assert k.press("Bksp") == ("press", "backspace")
    assert k.press("Space") == ("press", "space")
    assert k.press("Hide") == ("hide",) and k.press("Move") == ("move",)


def test_toolbar_and_scroll_layouts():
    ids = [b[0] for b in toolbar_layout("Absolute")[0]]
    assert ids == ["scroll", "keyboard", "dictate", "mode"]
    labels = [b[1] for b in scroll_layout(direction=1)[0]]
    assert labels[0].endswith("...") and not labels[2].endswith("...")


def test_place_centred_stays_on_screen():
    assert place_centred((960, 540), (200, 100), (1920, 1080)) == (860, 490)
    assert place_centred((0, 0), (200, 100), (1920, 1080)) == (10, 10)
    assert place_centred((1920, 1080), (200, 100), (1920, 1080)) == (1710, 970)
