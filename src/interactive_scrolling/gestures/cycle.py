"""Movement-history arbiter (Brief 014, Motion Engine 4.0).

The Brief 014 recordings show one dominant failure on real data: when the first deliberate
stroke of a series is missed (the hand was re-detected while already moving, the pointing pose
was lost in motion blur, or the stroke stopped short), its natural return qualifies as the
opposite swipe. From then on every real stroke is taken as the *return* of that false swipe,
and the engine stays in the wrong phase (a "phase lock": six upward strokes gave Down x5).

The recognizers only remember strokes they followed as candidates. The arbiter instead keeps
the control hand's raw trajectory (index fingertip, the last ``HISTORY_S`` seconds) and splits
it into movements along each axis with a turning-point (zig-zag) filter. Before a directional
event is emitted, it looks at the movement just before the current one:

* If it went the *opposite* way, travelled a comparable distance, was **not** itself emitted
  as a gesture and ended without a pause, the two movements form one cycle and one of them is
  the return of the other. In real motion the deliberate stroke is the faster one (mean speed,
  83 % of 270 stroke / return pairs in the development recordings; amplitude does not differ),
  so the current movement is emitted only if it is at least ``speed_ratio`` times as fast as
  the previous one, or goes clearly past where the previous one started (a deliberate
  reversal, as in Brief 013). Otherwise it is treated as that movement's return.
* Otherwise the event passes unchanged (the recognizers' own return memory handles returns of
  emitted strokes).

The arbiter never creates an event; it can only hold one back. A vetoed movement is itself
remembered as "not emitted", so the next opposite movement is again compared with it - this is
what lets a locked phase recover after one cycle instead of never.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

NS = 1_000_000_000


@dataclass(frozen=True)
class ArbiterOptions:
    enabled: bool = False
    history_s: float = 2.5
    turn_palms: float = 0.15
    """A turning point is confirmed when the signal reverses by this much (palm lengths)."""
    min_amp_fraction: float = 0.5
    """The previous movement must have travelled at least this fraction of the swipe distance."""
    pause_s: float = 0.35
    """A dwell at least this long at the turning point separates two deliberate strokes."""
    speed_ratio: float = 1.0
    """The current movement must be at least this many times as fast (mean speed so far) as
    the previous one to count as a stroke rather than its return."""
    beyond: float = 1.0
    """...or travel this many swipe distances beyond the previous movement's start."""
    max_amp_fraction: float = 3.0
    """Previous movements longer than this many swipe distances are the hand arriving or
    leaving, not a stroke of the cycle."""
    max_gap_s: float = 1.2
    """The previous movement must have ended at most this long before the current one began."""


@dataclass
class Movement:
    sign: int
    t0: int
    t1: int
    p0: float
    p1: float
    emitted: bool = False

    @property
    def amp(self) -> float:
        return abs(self.p1 - self.p0)

    @property
    def speed(self) -> float:
        return self.amp / max((self.t1 - self.t0) / NS, 0.03)


class MovementHistory:
    """Online turning-point segmentation of one axis (positions in palm lengths)."""

    def __init__(self, turn: float) -> None:
        self.turn = turn
        self.done: deque[Movement] = deque(maxlen=12)
        self.current: Movement | None = None
        self._ext_t = 0
        self._ext_p = 0.0
        self._last_t = 0
        self._last_p = 0.0
        self.samples: deque[tuple[int, float]] = deque(maxlen=150)

    def reset(self) -> None:
        self.done.clear()
        self.current = None
        self.samples.clear()

    def dwell_s(self, t_center: int, p_center: float, band: float) -> float:
        """Time the signal stayed within ``band`` of ``p_center`` around ``t_center``
        (contiguous stretch containing it): a pause at a turning point."""
        pts = list(self.samples)
        idx = min(range(len(pts)), key=lambda i: abs(pts[i][0] - t_center), default=None)
        if idx is None:
            return 0.0
        a = b = idx
        while a > 0 and abs(pts[a - 1][1] - p_center) <= band:
            a -= 1
        while b < len(pts) - 1 and abs(pts[b + 1][1] - p_center) <= band:
            b += 1
        return (pts[b][0] - pts[a][0]) / NS

    def position_at(self, t: int) -> float:
        """Recorded position at (the sample nearest to) time ``t``."""
        if not self.samples:
            return 0.0
        return min(self.samples, key=lambda tp: abs(tp[0] - t))[1]

    def update(self, t: int, p: float) -> None:
        self._last_t, self._last_p = t, p
        self.samples.append((t, p))
        cur = self.current
        if cur is None:
            self.current = Movement(0, t, t, p, p)
            self._ext_t, self._ext_p = t, p
            return
        if cur.sign == 0:
            if abs(p - cur.p0) >= self.turn:
                cur.sign = 1 if p > cur.p0 else -1
                cur.p1, cur.t1 = p, t
                self._ext_t, self._ext_p = t, p
            return
        if (p - self._ext_p) * cur.sign > 0:  # continuing: new extreme
            self._ext_t, self._ext_p = t, p
            cur.p1, cur.t1 = p, t
        elif abs(p - self._ext_p) >= self.turn:  # reversed: close the movement at the extreme
            cur.p1, cur.t1 = self._ext_p, self._ext_t
            self.done.append(cur)
            self.current = Movement(-cur.sign, self._ext_t, t, self._ext_p, p)
            self._ext_t, self._ext_p = t, p

    def previous(self) -> Movement | None:
        return self.done[-1] if self.done else None


class CycleArbiter:
    def __init__(self, options: ArbiterOptions) -> None:
        self.options = options
        self.axes = (MovementHistory(options.turn_palms), MovementHistory(options.turn_palms))
        self.vetoes = 0
        self._scale = 1.0
        self._track: int | None = None

    def reset(self) -> None:
        for axis in self.axes:
            axis.reset()
        self._track = None

    def observe(
        self, t_ns: int, track_id: int, point_px: tuple[float, float], scale_px: float
    ) -> None:
        if self._track is not None and track_id != self._track:
            self.reset()
        self._track = track_id
        self._scale = max(scale_px, 1.0)
        for axis, value in zip(self.axes, point_px, strict=True):
            axis.update(t_ns, value / self._scale)

    def allow(
        self, axis_index: int, sign: int, distance_palms: float, t_ns: int
    ) -> tuple[bool, str]:
        """May a swipe along ``axis_index`` in direction ``sign`` (image axes) be emitted now?"""
        o = self.options
        hist = self.axes[axis_index]
        cur = hist.current
        prev = hist.previous()
        if not o.enabled or cur is None or prev is None or cur.sign != sign or prev.sign != -sign:
            return True, ""
        if prev.emitted:
            return True, ""  # the recognizers' own return memory handles this case
        if prev.amp > o.max_amp_fraction * max(distance_palms, 0.3):
            return True, ""  # far larger than a swipe: the hand arriving or leaving
        if (cur.t0 - prev.t0) / NS > o.history_s or prev.amp < o.min_amp_fraction * distance_palms:
            return True, ""
        gap = (cur.t0 - prev.t1) / NS
        if gap > o.max_gap_s:
            return True, ""
        # A pause at the turning point separates two deliberate strokes.
        if hist.dwell_s(prev.t1, prev.p1, o.turn_palms * 0.5) >= o.pause_s:
            return True, ""
        beyond = (cur.p1 - prev.p0) * sign
        if beyond >= o.beyond * distance_palms:
            return True, ""
        # Like with like: both movements over the same time from their start (the current one
        # is still accelerating when the recognizer qualifies it).
        elapsed = max(t_ns - cur.t0, int(0.03 * NS))
        now_amp = abs(hist.position_at(t_ns) - cur.p0)
        prev_amp = abs(hist.position_at(min(prev.t0 + elapsed, prev.t1)) - prev.p0)
        if now_amp >= o.speed_ratio * prev_amp:
            return True, ""
        self.vetoes += 1
        return False, "return of a faster movement that was not recognized"

    def mark_emitted(self, axis_index: int) -> None:
        cur = self.axes[axis_index].current
        if cur is not None:
            cur.emitted = True
