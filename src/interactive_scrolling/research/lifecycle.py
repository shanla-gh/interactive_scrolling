"""Candidate motion lifecycles for research (Brief 016A, M156). **Not used by the application.**

The production recognizers (``gestures/``) decide each stroke from its own frames: the pointing
pose must be held at its ends, and the return memory only knows strokes the recognizer followed.
Brief 014 traced the dominant real failure to that coupling: when a fast first stroke loses the
pose label, nothing remembers it, its natural return qualifies as the opposite command, and
every later stroke is then suppressed as the "return" of that false command (phase lock).

``PhaseLifecycle`` is a candidate that separates the three questions the production engine
answers together:

1. **Physical movement** (pose-independent): the control fingertip's trajectory is segmented
   into movements along the dominant axis (onset, peak speed, travel, end) whether or not the
   pose was recognised in every frame. Every substantial movement is part of the lifecycle,
   recognised or not.
2. **Engagement** (series-level intent context): commands are emitted only while the hand is
   *engaged* - the pointing pose was seen within ``engage_s`` before the movement's onset or
   during it. A fast stroke that blurs the finger keeps the context of the pointing hand that
   started it. An open hand or a fist ends engagement at once.
3. **Phase** (stroke or return): inside a series, movements alternate stroke / return. The first
   movement from rest is the stroke (strong prior). Each completed opposite pair adds evidence
   from relative speed (the stroke was the faster movement in 83 % of 270 real pairs, Brief 014).
   If the accumulated evidence contradicts the current phase, the series is re-phased - a locked
   phase recovers after about one cycle instead of never. A movement that continues clearly past
   the previous stroke's start is a deliberate reversal and starts a new series.

What it cannot do (CP 156.4): a single movement whose stroke and return are equally fast, with
no rest before it and no pose difference, is ambiguous from motion alone; the evidence only
accumulates over repeated cycles. The ``ambiguous_return_first`` scenario documents this.

The candidate emits only the four directional swipes; static gestures stay with production.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from interactive_scrolling.gestures.pose import PoseLabel, analyze_pose
from interactive_scrolling.vision.landmarks import TrackingResult

NS = 1_000_000_000
TIP, WRIST, MIDDLE_MCP = 8, 0, 9
MAX_REPEAT_SKIP = 2
SPEED_EVIDENCE = math.log(0.83 / 0.17)
"""Log-likelihood ratio of one stroke/return pair's speed order (Brief 014: 83 %)."""


@dataclass(frozen=True)
class LabEvent:
    """A recognizer decision in the research lab (any candidate, any source)."""

    t_ns: int
    gesture: str
    """up, down, left, right, or a static gesture name."""
    onset_ns: int | None = None
    reason: str = ""

    @property
    def decision_s(self) -> float | None:
        return None if self.onset_ns is None else (self.t_ns - self.onset_ns) / NS


@dataclass(frozen=True)
class LifecycleParams:
    distance_palms: float = 0.8
    """Travel along the axis before a stroke is decided (production default)."""
    min_peak_speed: float = 2.0
    """Palms per second (production default)."""
    direction_ratio: float = 1.8
    onset_speed: float = 1.0
    end_speed: float = 0.5
    rest_speed: float = 0.6
    rest_s: float = 0.6
    """A pause this long at low speed ends a series: the next movement is a fresh stroke."""
    engage_s: float = 1.2
    disengage_frames: int = 4
    """Consecutive open-palm or fist frames that end engagement."""
    lost_s: float = 0.35
    """A tracking gap this long ends the series (the phase is unknown afterwards)."""
    rephase_threshold: float = 1.0
    first_prior: float = 2.0
    """Evidence that the first movement from rest is the stroke."""
    unseen_prior: float = 0.3
    """...when the movement's onset was not observed (hand appeared while moving)."""
    beyond: float = 1.0
    """Swipe distances past the previous stroke's start that make an opposite movement a
    deliberate reversal."""
    return_memory_s: float = 2.5
    velocity_tau_s: float = 0.03


@dataclass
class _Movement:
    axis: int
    sign: int
    t0: int
    p0: tuple[float, float]
    onset_seen: bool
    engaged_at_onset: bool
    peak: float = 0.0
    t1: int = 0
    p1: tuple[float, float] = (0.0, 0.0)
    decided: bool = False
    emitted: bool = False
    is_return: bool = False
    frames: int = 0
    pose_frames: int = 0
    other_frames: int = 0
    """Open-palm or fist frames during the movement (an ordinary hand, not a command)."""

    def travel(self) -> float:
        return (self.p1[self.axis] - self.p0[self.axis]) * self.sign

    def mean_speed(self) -> float:
        return abs(self.travel()) / max((self.t1 - self.t0) / NS, 0.03)


@dataclass
class _Series:
    axis: int
    stroke_sign: int
    evidence: float
    """Log-odds that ``stroke_sign`` is the stroke direction."""
    last: _Movement | None = None
    history: list[_Movement] = field(default_factory=list)


class PhaseLifecycle:
    """The candidate lifecycle (see module docstring). ``update`` takes one frame."""

    name = "phase_lifecycle"

    def __init__(self, params: LifecycleParams | None = None) -> None:
        self.p = params or LifecycleParams()
        self.reset()

    def reset(self) -> None:
        self._last_t: int | None = None
        self._pos: tuple[float, float] | None = None
        self._vel = (0.0, 0.0)
        self._scale: float | None = None
        self._scales: deque[float] = deque(maxlen=15)
        self._move: _Movement | None = None
        self._series: _Series | None = None
        self._last_pointing_ns: int | None = None
        self._other_frames = 0
        self._still_since: int | None = None
        self._last_seen: int | None = None
        self._last_stroke: _Movement | None = None
        self.rephases = 0
        self.repeats_skipped = 0
        self._repeat_run = 0
        self._last_landmarks: np.ndarray | None = None
        self.trace: list[dict] = []

    # ------------------------------------------------------------------ helpers

    def _engaged(self, t: int) -> bool:
        return (
            self._last_pointing_ns is not None
            and t - self._last_pointing_ns <= int(self.p.engage_s * NS)
            and self._other_frames < self.p.disengage_frames
        )

    def _end_series(self) -> None:
        self._series = None

    def update(self, tracking: TrackingResult) -> list[LabEvent]:
        t = tracking.timestamp_ns
        hand = tracking.hands[0] if tracking.hands else None
        if len(tracking.hands) > 1 and self._pos is not None and self._scale:
            # The control hand: the one whose fingertip is nearest the previous position.
            w, h = tracking.image_width, tracking.image_height

            def dist(obs):  # type: ignore[no-untyped-def]
                x, y = obs.landmarks[TIP, 0] * w, obs.landmarks[TIP, 1] * h
                return math.hypot(-x / self._scale - self._pos[0], y / self._scale - self._pos[1])

            hand = min(tracking.hands, key=dist)
        if hand is None:
            if self._last_seen is not None and t - self._last_seen > int(self.p.lost_s * NS):
                self._end_series()
                self._move = None
                self._pos = None
                self._last_t = None
            return []
        lm = hand.landmarks
        if (
            self._last_landmarks is not None
            and self._repeat_run < MAX_REPEAT_SKIP
            and np.array_equal(lm, self._last_landmarks)
        ):
            # A repeated camera image (a driver padding a slow sensor): no new observation.
            # Treating it as one would read as a stop every other frame. Only short runs are
            # skipped: a driver pads single frames, a still hand is a real observation.
            self.repeats_skipped += 1
            self._repeat_run += 1
            return []
        self._repeat_run = 0
        self._last_landmarks = lm.copy()
        gap = self._last_seen is not None and t - self._last_seen > int(self.p.lost_s * NS)
        self._last_seen = t
        w, h = tracking.image_width, tracking.image_height
        palm = math.hypot(
            (lm[MIDDLE_MCP, 0] - lm[WRIST, 0]) * w, (lm[MIDDLE_MCP, 1] - lm[WRIST, 1]) * h
        )
        pose = analyze_pose(hand, w, h)
        if pose.label is PoseLabel.POINTING:
            self._last_pointing_ns = t
            self._other_frames = 0
        elif pose.label in (PoseLabel.OPEN_PALM, PoseLabel.FIST):
            self._other_frames += 1
        if self._move is None or self._scale is None:
            self._scales.append(max(palm, 1.0))
            self._scale = sorted(self._scales)[len(self._scales) // 2]
        s = self._scale
        # User frame (x towards the user's right), palm units.
        pos = (-lm[TIP, 0] * w / s, lm[TIP, 1] * h / s)
        events: list[LabEvent] = []
        if gap:
            self._end_series()
            self._move = None
            self._pos = None
        if self._pos is None or self._last_t is None:
            self._pos, self._last_t, self._vel = pos, t, (0.0, 0.0)
            self._appeared_ns = t
            return []
        dt = max((t - self._last_t) / NS, 1e-3)
        raw = ((pos[0] - self._pos[0]) / dt, (pos[1] - self._pos[1]) / dt)
        a = min(1.0, dt / max(self.p.velocity_tau_s, 1e-3))
        self._vel = (
            self._vel[0] + a * (raw[0] - self._vel[0]),
            self._vel[1] + a * (raw[1] - self._vel[1]),
        )
        self._pos, self._last_t = pos, t
        speed = math.hypot(*self._vel)
        if speed < self.p.rest_speed:
            if self._still_since is None:
                self._still_since = t
            elif t - self._still_since >= int(self.p.rest_s * NS) and self._move is None:
                self._end_series()
        else:
            self._still_since = None

        move = self._move
        if move is not None:
            move.frames += 1
            move.pose_frames += pose.label is PoseLabel.POINTING
            move.other_frames += pose.label in (PoseLabel.OPEN_PALM, PoseLabel.FIST)
            along = self._vel[move.axis] * move.sign
            move.peak = max(move.peak, along)
            move.p1, move.t1 = pos, t
            if pose.label is PoseLabel.POINTING:
                move.engaged_at_onset = True  # the pose appears during the movement
            if not move.decided:
                event = self._decide(move, t)
                if event is not None:
                    events.append(event)
            elif move.is_return:
                event = self._reversal(move, t)
                if event is not None:
                    events.append(event)
            if along < self.p.end_speed:
                self._finish(move)
                self._move = None
            return events
        # No movement in progress: onset?
        axis = 1 if abs(self._vel[1]) >= abs(self._vel[0]) else 0
        v_axis, v_cross = abs(self._vel[axis]), abs(self._vel[1 - axis])
        if v_axis >= self.p.onset_speed and v_axis >= v_cross:
            sign = 1 if self._vel[axis] > 0 else -1
            onset_seen = t - getattr(self, "_appeared_ns", t) > int(0.15 * NS)
            # Measure from where the fingertip was one frame ago (part of the onset is done).
            start = (pos[0] - raw[0] * dt, pos[1] - raw[1] * dt)
            self._move = _Movement(axis, sign, t, start, onset_seen, self._engaged(t), p1=pos, t1=t)
        return events

    # ------------------------------------------------------------------ decisions

    def _decide(self, m: _Movement, t: int) -> LabEvent | None:
        p = self.p
        d = (m.p1[0] - m.p0[0], m.p1[1] - m.p0[1])
        along = d[m.axis] * m.sign
        cross = abs(d[1 - m.axis])
        if along < p.distance_palms:
            return None
        m.decided = True
        if cross * p.direction_ratio > along or m.peak < p.min_peak_speed:
            self._note(m, t, "not a swipe (diagonal or slow)")
            return None
        series = self._series
        if series is not None and series.axis != m.axis:
            series = self._series = None
        if series is None:
            prior = p.first_prior if m.onset_seen else p.unseen_prior
            last = self._last_stroke
            if (
                last is not None
                and last.axis == m.axis
                and last.sign == -m.sign
                and t - last.t1 <= int(p.return_memory_s * NS)
                and abs(m.p0[m.axis] - last.p1[m.axis]) <= 0.6
            ):
                # Opposite movement starting where the last stroke ended: its late return.
                series = self._series = _Series(m.axis, last.sign, p.first_prior, last)
            else:
                series = self._series = _Series(m.axis, m.sign, prior)
        if m.sign == series.stroke_sign:
            m.is_return = False
        else:
            prev = series.last
            beyond = 0.0
            if prev is not None and prev.sign == -m.sign:
                beyond = (m.p1[m.axis] - prev.p0[m.axis]) * m.sign
            again = prev is not None and prev.sign == m.sign and prev.is_return
            if beyond >= p.beyond * p.distance_palms or again:
                # Clearly past the previous stroke's start, or a second movement in the same
                # direction as a return (nobody returns twice): a deliberate reversal.
                series = self._series = _Series(m.axis, m.sign, p.first_prior)
                m.is_return = False
            else:
                m.is_return = True
        if m.is_return:
            self._note(m, t, "return")
            return None
        return self._emit(m, t, "stroke")

    def _emit(self, m: _Movement, t: int, reason: str) -> LabEvent | None:
        if (
            not (m.engaged_at_onset or self._engaged(t))
            or m.other_frames >= self.p.disengage_frames
        ):
            self._note(m, t, "not engaged (no pointing hand recently, or an open hand / fist)")
            return None
        m.emitted = True
        name = {(1, -1): "up", (1, 1): "down", (0, 1): "right", (0, -1): "left"}[(m.axis, m.sign)]
        self._note(m, t, f"emitted ({reason})")
        return LabEvent(t, name, m.t0, reason)

    def _reversal(self, m: _Movement, t: int) -> LabEvent | None:
        """A movement taken as a return that keeps going past the previous stroke's start by
        ``beyond`` swipe distances is a deliberate reversal after all (decided when it gets
        there, not at the return's own decision point)."""
        series = self._series
        prev = series.last if series is not None else None
        if series is None or prev is None or prev.sign != -m.sign or prev.axis != m.axis:
            return None
        beyond = (m.p1[m.axis] - prev.p0[m.axis]) * m.sign
        if beyond < self.p.beyond * self.p.distance_palms:
            return None
        m.is_return = False
        self._series = _Series(m.axis, m.sign, self.p.first_prior)
        return self._emit(m, t, "reversal")

    def _finish(self, m: _Movement) -> None:
        if not m.decided:
            return  # too small to be part of a cycle
        series = self._series
        if series is None or series.axis != m.axis:
            return
        prev = series.last
        if prev is not None and prev.sign == -m.sign and prev.decided:
            # A completed opposite pair: the faster one is likely the stroke.
            faster = prev if prev.peak >= m.peak else m  # peak speed: robust to onset cuts
            series.evidence += (
                SPEED_EVIDENCE if faster.sign == series.stroke_sign else -SPEED_EVIDENCE
            )
            if series.evidence < -self.p.rephase_threshold:
                series.stroke_sign = -series.stroke_sign
                series.evidence = -series.evidence
                self.rephases += 1
        series.last = m
        series.history.append(m)
        if not m.is_return:
            self._last_stroke = m

    def _note(self, m: _Movement, t: int, what: str) -> None:
        self.trace.append({"t_ns": t, "axis": m.axis, "sign": m.sign, "what": what})
