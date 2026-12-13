"""Circular-gesture candidate (Brief 016A, M159). **Research only; not connected to Live Control.**

Approved future interaction: one roughly complete circle, clockwise or counter-clockwise,
requests Refresh. People do not draw perfect circles, so the recognizer accepts ellipses and
uneven speed, and decides on *signed angular accumulation* around the trajectory's own centre:

* the tracked point (fingertip for the finger variant, palm centre for the whole-hand variant)
  is kept for the last ``window_s`` seconds, in palm lengths, in the user's frame;
* for candidate windows ending at the current frame, the centre is the window's centroid, the
  angles of the points around it are unwrapped, and the swept angle is their net change;
* a circle is recognised when a window sweeps at least ``min_sweep_deg`` with: a radius within
  bounds (not a wiggle, not the hand leaving), a bounded radius spread (an ellipse up to about
  ``max_aspect``:1, not a line), angular steps mostly in one direction (not a back-and-forth),
  and a duration within bounds;
* v2 adds a circularity criterion (see ``CircleParams.min_circularity``): v1 accepted the thin
  loops a real swipe and its return draw (Brief 016A measurement, CIRCLE section of
  ``TEMPORAL_ML_RESEARCH_016.md``);
* after an event the history is cleared: a second event needs a second complete revolution
  (one event per completed cycle).

Arbitration with directional swipes (CP 159.2) is not solved here: ``scripts/circle_lab_016.py``
measures how often the production swipe recognizers fire *during* circles, which is the size of
that problem. Delaying every swipe to wait for a possible circle is rejected by the brief.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass

import numpy as np

from interactive_scrolling.research.lifecycle import LabEvent
from interactive_scrolling.vision.landmarks import TrackingResult

NS = 1_000_000_000
PALM_POINTS = (0, 5, 9, 13, 17)


@dataclass(frozen=True)
class CircleParams:
    point: str = "fingertip"
    """``fingertip`` (finger-only circle) or ``palm`` (whole-hand circle)."""
    window_s: float = 2.0
    min_duration_s: float = 0.35
    min_sweep_deg: float = 300.0
    min_radius_palms: float = 0.3
    max_radius_palms: float = 3.0
    max_aspect: float = 2.6
    """Largest accepted ratio of the farthest to the nearest radius quartile (ellipses)."""
    min_monotonic: float = 0.8
    """Share of angular steps in the dominant direction."""
    min_circularity: float = 0.0
    """Isoperimetric quotient 4*pi*area/perimeter^2 of the swept path (1 = circle, about 0.84
    for a 2:1 ellipse, near 0 for a thin loop such as a swipe and a return on different arcs).
    0 disables the criterion (v1)."""
    min_flow: float = 0.0
    """10th-percentile point speed over the median point speed in the window. A swipe and its
    return reverse (the speed passes through zero); a drawn circle keeps moving. 0 disables."""


class CircleRecognizer:
    name = "circle"

    def __init__(self, params: CircleParams | None = None) -> None:
        self.p = params or CircleParams()
        self.reset()

    def reset(self) -> None:
        self._pts: deque[tuple[int, float, float]] = deque()
        self._scale: float | None = None
        self.checked_windows = 0

    def update(self, tracking: TrackingResult) -> list[LabEvent]:
        t = tracking.timestamp_ns
        if not tracking.hands:
            if self._pts and t - self._pts[-1][0] > int(0.3 * NS):
                self._pts.clear()  # a tracking gap breaks the trajectory
            return []
        hand = tracking.hands[0]
        w, h = tracking.image_width, tracking.image_height
        lm = hand.landmarks
        palm = math.hypot((lm[9, 0] - lm[0, 0]) * w, (lm[9, 1] - lm[0, 1]) * h)
        self._scale = palm if self._scale is None else 0.9 * self._scale + 0.1 * palm
        s = max(self._scale, 1.0)
        if self.p.point == "palm":
            px = float(np.mean(lm[list(PALM_POINTS), 0])) * w
            py = float(np.mean(lm[list(PALM_POINTS), 1])) * h
        else:
            px, py = float(lm[8, 0]) * w, float(lm[8, 1]) * h
        self._pts.append((t, -px / s, py / s))
        while self._pts and self._pts[0][0] < t - int(self.p.window_s * NS):
            self._pts.popleft()
        event = self._check(t)
        return [event] if event is not None else []

    def _check(self, t: int) -> LabEvent | None:
        pts = list(self._pts)
        n = len(pts)
        if n < 8:
            return None
        arr = np.array([(x, y) for _, x, y in pts])
        ts = np.array([p[0] for p in pts])
        # Latest-first candidate starts: the shortest window that already completes a circle
        # decides as early as possible.
        for start in range(n - 8, -1, -2):
            dur = (t - ts[start]) / NS
            if dur < self.p.min_duration_s:
                continue
            self.checked_windows += 1
            seg = arr[start:]
            c = seg.mean(axis=0)
            rel = seg - c
            r = np.hypot(rel[:, 0], rel[:, 1])
            med = float(np.median(r))
            if not self.p.min_radius_palms <= med <= self.p.max_radius_palms:
                continue
            q1, q3 = np.percentile(r, [10, 90])
            if q1 <= 1e-6 or q3 / q1 > self.p.max_aspect:
                continue
            ang = np.unwrap(np.arctan2(rel[:, 1], rel[:, 0]))
            sweep = math.degrees(ang[-1] - ang[0])
            if abs(sweep) < self.p.min_sweep_deg:
                continue
            steps = np.diff(ang)
            moving = steps[np.abs(steps) > 1e-4]
            if not len(moving):
                continue
            sign = 1 if sweep > 0 else -1
            if float((np.sign(moving) == sign).mean()) < self.p.min_monotonic:
                continue
            if self.p.min_circularity > 0 and circularity(seg) < self.p.min_circularity:
                continue
            if self.p.min_flow > 0:
                dt = np.maximum(np.diff(ts[start:]) / NS, 1e-3)
                speed = np.hypot(*np.diff(seg, axis=0).T) / dt
                med_speed = float(np.median(speed))
                if med_speed <= 0 or float(np.percentile(speed, 10)) / med_speed < self.p.min_flow:
                    continue
            self._pts.clear()
            # User frame: x towards the user's right, y down - a positive sweep is clockwise
            # as the user sees it.
            name = "circle_cw" if sweep > 0 else "circle_ccw"
            return LabEvent(t, name, int(ts[start]), f"sweep {sweep:.0f} deg, r {med:.2f} palms")
        return None


def circularity(points: np.ndarray) -> float:
    """4*pi*A/P^2 of the closed polygon through ``points`` (shoelace area)."""
    x, y = points[:, 0], points[:, 1]
    area = 0.5 * abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))))
    closed = np.vstack([points, points[:1]])
    perimeter = float(np.sum(np.hypot(*np.diff(closed, axis=0).T)))
    return 4 * math.pi * area / perimeter**2 if perimeter > 1e-9 else 0.0


def circle_path(
    center: tuple[float, float],
    radius_px: tuple[float, float],
    seconds_per_turn: float,
    turns: float,
    clockwise: bool,
    start_s: float = 0.6,
    phase_deg: float = 90.0,
):  # type: ignore[no-untyped-def]
    """A position function for ``tests.gesture_helpers``-style scripted hands and for the lab:
    rest, then ``turns`` revolutions of an ellipse in the *user's* view (image x is flipped),
    then rest."""
    rx, ry = radius_px
    direction = 1.0 if clockwise else -1.0

    def position(t: float) -> tuple[float, float]:
        u = min(max(t - start_s, 0.0), turns * seconds_per_turn) / seconds_per_turn
        a = math.radians(phase_deg) + direction * 2 * math.pi * u
        # User frame (x right, y down) -> image frame: x flips.
        ux, uy = rx * math.cos(a), ry * math.sin(a)
        return (center[0] - ux, center[1] + uy)

    return position
