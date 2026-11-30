"""Brief 014: movement history (turning-point segmentation) and the optional arbiter."""

from __future__ import annotations

from interactive_scrolling.gestures.cycle import ArbiterOptions, CycleArbiter, MovementHistory

MS = 1_000_000


def feed(hist: MovementHistory, points: list[tuple[int, float]]) -> None:
    for t_ms, p in points:
        hist.update(t_ms * MS, p)


def test_small_wobbles_do_not_split_a_movement() -> None:
    hist = MovementHistory(0.3)
    # up 2 palms with a 0.1 wobble in the middle, then back down 1.5
    path = [
        (0, 0.0),
        (30, 0.5),
        (60, 1.0),
        (90, 0.9),
        (120, 1.5),
        (150, 2.0),
        (180, 1.5),
        (210, 0.5),
    ]
    feed(hist, path)
    assert len(hist.done) == 1
    first = hist.done[0]
    assert first.sign == 1 and abs(first.amp - 2.0) < 1e-9
    assert hist.current is not None and hist.current.sign == -1


def test_dwell_measures_a_pause_at_the_turning_point() -> None:
    hist = MovementHistory(0.3)
    path = [(0, 0.0), (100, 1.0), (200, 1.02), (300, 0.99), (400, 1.01), (500, 0.3)]
    feed(hist, path)
    prev = hist.done[-1]
    assert hist.dwell_s(prev.t1, prev.p1, 0.15) >= 0.29


def test_disabled_arbiter_never_holds_back() -> None:
    arb = CycleArbiter(ArbiterOptions(enabled=False))
    for i, y in enumerate([0, 50, 100, 150, 100, 50, 0]):
        arb.observe(i * 30 * MS, 1, (0.0, float(y)), 50.0)
    assert arb.allow(1, -1, 0.8, 200 * MS) == (True, "")


def test_enabled_arbiter_holds_back_the_slower_return_of_a_missed_fast_stroke() -> None:
    arb = CycleArbiter(ArbiterOptions(enabled=True, pause_s=0.5))
    # a fast downward stroke (2 palms in 0.1 s) that no recognizer emitted, then a slow return
    # (strokes over 3 swipe distances are the hand arriving and are never used)
    t = 0
    for y in (0, 40, 80, 100):
        arb.observe(t * MS, 1, (0.0, float(y)), 50.0)
        t += 33
    for y in (95, 85, 75, 65, 55):
        arb.observe(t * MS, 1, (0.0, float(y)), 50.0)
        t += 100
    allowed, why = arb.allow(1, -1, 0.8, t * MS)
    assert not allowed and "faster" in why
