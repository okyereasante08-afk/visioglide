"""Tests for smoothing and mouse-safety helpers. Does NOT move the real mouse."""
import numpy as np

from handsfree.mouse_control import HotKeys, MouseController, clamp_off_corners
from handsfree.smoothing import OneEuroFilter

FPS = 30


def run(signal):
    f = OneEuroFilter(min_cutoff=0.8, beta=0.05)
    return np.array([f(x, i / FPS) for i, x in enumerate(signal)])


def test_constant_input_unchanged():
    assert np.allclose(run([5.0] * 60), 5.0)


def test_reduces_jitter_at_rest():
    noise = np.random.default_rng(0).normal(0, 0.4, 300)   # like measured raw yaw jitter
    out = run(noise)
    assert out[30:].std() < noise[30:].std() / 3


def test_step_is_followed():
    out = run([0.0] * 30 + [10.0] * 60)        # sudden 10 degree head turn
    assert out[-1] > 9.5                        # reaches target within 2 s
    assert 0 < out[31] < 10                     # but not instantly (filtering happens)


def test_reset_restarts_from_next_value():
    f = OneEuroFilter()
    f(0.0, 0.0)
    f(0.0, 0.1)
    f.reset()
    assert f(7.0, 0.2) == 7.0


def test_clamp_never_hits_corners():
    w, h = 1920, 1080
    corners = {(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)}
    for x, y in [(0, 0), (1919, 1079), (-50, 5000), (1919, 0)]:
        assert clamp_off_corners(x, y, w, h) not in corners
    assert clamp_off_corners(960, 540, w, h) == (960, 540)


def test_hotkeys_report_once_per_press():
    state = {1: False}
    hk = HotKeys(bindings={"pause": [(1,)]}, is_down=lambda k: state[k])
    state[1] = True
    assert hk.poll() == {"pause"}
    assert hk.poll() == set()      # still held: not reported again
    state[1] = False
    assert hk.poll() == set()
    state[1] = True
    assert hk.poll() == {"pause"}


def test_hotkey_chord_needs_all_keys():
    state = {1: False, 2: False, 3: False}
    hk = HotKeys(bindings={"stop": [(3,), (1, 2)]}, is_down=lambda k: state[k])
    state[1] = True
    assert hk.poll() == set()      # only half of the chord
    state[2] = True
    assert hk.poll() == {"stop"}
    state[1] = state[2] = False
    state[3] = True
    assert hk.poll() == {"stop"}   # alternative single key also works


class FakeMouse:
    def __init__(self):
        self.pos = (0, 0)
        self.moves = []

    def move_to(self, x, y):
        self.pos = (x, y)
        self.moves.append((x, y))


def make_controller():
    fake = FakeMouse()
    mc = MouseController(1920, 1080, takeover_px=30,
                         get_pos=lambda: fake.pos, move_to=fake.move_to)
    return mc, fake


def test_controller_starts_paused_and_sends_nothing():
    mc, fake = make_controller()
    assert mc.enabled is False
    assert mc.move(100, 100) and fake.moves == []


def test_pause_stops_movement():
    mc, fake = make_controller()
    mc.enabled = True
    mc.move(100, 100)
    mc.enabled = False
    mc.move(500, 500)
    assert fake.moves == [(100, 100)]


def test_physical_mouse_takeover_pauses():
    mc, fake = make_controller()
    mc.enabled = True
    mc.move(100, 100)
    fake.pos = (400, 300)              # someone moves the real mouse
    assert mc.move(110, 100) is False
    assert mc.enabled is False and fake.moves == [(100, 100)]


def test_small_rounding_difference_is_not_takeover():
    mc, fake = make_controller()
    mc.enabled = True
    mc.move(100, 100)
    fake.pos = (101, 99)
    assert mc.move(120, 100) is True and mc.enabled
