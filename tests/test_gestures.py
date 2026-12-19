"""Tests for the double-nod detector, head-scroll mode and title-bar target lookup.

Head motion is synthetic (pitch traces sampled at 30 FPS), not recorded from users.
"""
import math

from handsfree.gestures import HeadScroll, NodDetector
from handsfree.targets import caption_hit
from handsfree.ui_layout import toolbar_layout

FPS = 30


def feed(det, trace, t0=0.0):
    """trace: list of pitch values at 30 FPS. Returns the times at which det fired."""
    fired = []
    for i, p in enumerate(trace):
        t = t0 + i / FPS
        if det.update(p, t):
            fired.append(t)
    return fired


def still(deg, seconds):
    return [deg] * int(seconds * FPS)


def nod(depth=12.0, seconds=0.4):
    """One down-and-back nod (pitch dips to -depth and returns), half a sine wave."""
    n = int(seconds * FPS)
    return [-depth * math.sin(math.pi * i / n) for i in range(n + 1)]


def test_double_nod_fires_once():
    det = NodDetector()
    trace = still(0, 1) + nod() + still(0, 0.2) + nod() + still(0, 1)
    fired = feed(det, trace)
    assert len(fired) == 1
    assert det.gesture_start is not None and 1.0 <= det.gesture_start <= 1.2


def test_single_nod_does_not_fire():
    assert feed(NodDetector(), still(0, 1) + nod() + still(0, 3)) == []


def test_single_nod_with_overshoot_does_not_fire():
    # down 12 deg, then bounces up 10 deg past neutral, then rests
    overshoot = nod() + [10 * math.sin(math.pi * i / 9) for i in range(10)]
    assert feed(NodDetector(), still(0, 1) + overshoot + still(0, 3)) == []


def test_nods_too_far_apart_do_not_fire():
    trace = still(0, 1) + nod() + still(0, 2.5) + nod() + still(0, 1)
    assert feed(NodDetector(), trace) == []


def test_small_nods_do_not_fire():
    trace = still(0, 1) + nod(depth=4) + nod(depth=4) + still(0, 1)
    assert feed(NodDetector(), trace) == []


def test_slowly_looking_down_and_up_does_not_fire():
    # looking at the bottom of the screen and back, twice, at a natural slow pace
    slow = [-15 * math.sin(math.pi * i / 60) for i in range(61)]  # 2 s each
    assert feed(NodDetector(), still(0, 1) + slow + slow + still(0, 1)) == []


def test_held_tilt_then_double_nod_from_new_position_fires():
    # user rests looking low (-15 deg), then double-nods from there
    trace = still(0, 1) + still(-15, 3) + [p - 15 for p in nod() + still(0, 0.2) + nod()]
    assert len(feed(NodDetector(), trace)) == 1


def test_head_scroll_rate_and_deadzone():
    hs = HeadScroll(deadzone=4, full_deg=15, max_rate=10, exponent=1.5)
    hs.start((500, 500), ref_pitch=2.0)
    assert hs.rate(2.0) == 0 and hs.rate(5.5) == 0          # inside dead zone
    assert hs.rate(2.0 + 15) == 10 and hs.rate(2.0 - 30) == -10
    assert 0 < hs.rate(2.0 + 8) < 10                       # partial tilt = partial speed


def test_head_scroll_accumulates_whole_notches():
    hs = HeadScroll(deadzone=4, full_deg=15, max_rate=10, exponent=1.0)
    hs.start((0, 0), ref_pitch=0.0)
    total = sum(hs.notches(-15.0, 1 / 30) for _ in range(30))  # full tilt down for 1 s
    assert total in (-10, -9)
    hs.stop()
    assert hs.notches(-15.0, 1.0) == 0


def test_caption_hit():
    buttons = [((1749, 1, 1806, 43), "Minimize"), ((1863, 1, 1921, 43), "Close")]
    hit = caption_hit((1777, 20), buttons)
    assert hit.name == "Minimize" and hit.kind == "click"
    assert caption_hit((1830, 20), buttons) is None


def test_toolbar_shows_head_scroll():
    buttons, _, _ = toolbar_layout("Absolute", head_scroll=True)
    assert "nod" in buttons[0][1]


def test_toolbar_dictate_label():
    buttons, _, _ = toolbar_layout("Absolute", dictation="recording")
    assert any(b[0] == "dictate" and "Stop" in b[1] for b in buttons)


def test_resample_and_clean_text():
    import numpy as np
    from handsfree.speech import clean_text, resample
    out = resample(np.ones(44100, np.float32), 44100)
    assert out.size == 16000 and abs(out.mean() - 1) < 1e-6
    assert clean_text([" Hello.", "  ", " World "]) == "Hello. World "
    assert clean_text([]) == ""
