"""Dwell-click logic tests (no real clicks)."""
from handsfree.cursor_mapping import AbsoluteMapper
from handsfree.dwell import DwellClicker
from handsfree.mouse_control import MouseController


def feed(d, positions, t0=0.0, dt=1 / 30):
    """Feed positions at 30 FPS; return list of (progress, click) and the end time."""
    out = [d.update(p, t0 + i * dt) for i, p in enumerate(positions)]
    return out, t0 + len(positions) * dt


def test_no_click_without_moving_first():
    d = DwellClicker(dwell_time=1.0, radius=35)
    out, _ = feed(d, [(500, 500)] * 90)        # resting 3 s right after start
    assert not any(c for _, c in out)


def test_click_after_move_then_rest():
    d = DwellClicker(dwell_time=1.0, radius=35)
    out, _ = feed(d, [(100, 100), (500, 500)] + [(505, 498)] * 40)
    clicks = [i for i, (_, c) in enumerate(out) if c]
    assert len(clicks) == 1
    assert 30 <= clicks[0] <= 33              # ~1 s after arriving at (500, 500)


def test_no_repeat_click_until_cursor_leaves():
    d = DwellClicker(dwell_time=1.0, radius=35)
    out, t = feed(d, [(100, 100), (500, 500)] + [(500, 500)] * 120)
    assert sum(c for _, c in out) == 1
    out, _ = feed(d, [(700, 500)] + [(700, 500)] * 40, t0=t)   # move away, rest again
    assert sum(c for _, c in out) == 1


def test_small_wobble_does_not_restart_countdown():
    d = DwellClicker(dwell_time=1.0, radius=35)
    wobble = [(500 + (i % 5) * 4, 500 - (i % 3) * 5) for i in range(40)]
    out, _ = feed(d, [(100, 100)] + wobble)
    assert sum(c for _, c in out) == 1


def test_progress_increases_while_resting():
    d = DwellClicker(dwell_time=1.0, radius=35)
    out, _ = feed(d, [(100, 100), (500, 500)] + [(500, 500)] * 20)
    progress = [p for p, _ in out[2:]]
    assert progress == sorted(progress) and 0.5 < progress[-1] < 1


def test_reset_disarms():
    d = DwellClicker(dwell_time=1.0, radius=35)
    _, t = feed(d, [(100, 100), (500, 500)])
    d.reset()
    out, _ = feed(d, [(500, 500)] * 60, t0=t)
    assert not any(c for _, c in out)


def test_change_time_is_clamped():
    d = DwellClicker(dwell_time=1.0)
    for _ in range(50):
        d.change_time(0.1)
    assert d.dwell_time == 3.0
    for _ in range(50):
        d.change_time(-0.1)
    assert d.dwell_time == 0.3


def test_looking_away_detection():
    m = AbsoluteMapper(1920, 1080, yaw_range=25, pitch_range=19)
    n = (0, 0)
    assert not m.is_looking_away(25, 0, n)          # at screen edge: still pointing
    assert m.is_looking_away(40, 0, n)              # far beyond range
    assert m.is_looking_away(0, -30, n)


def test_click_only_when_enabled():
    clicks = []
    mc = MouseController(1920, 1080, get_pos=lambda: (0, 0), move_to=lambda x, y: None,
                         click=lambda: clicks.append(1))
    assert mc.click() is False and clicks == []
    mc.enabled = True
    assert mc.click() is True and clicks == [1]
