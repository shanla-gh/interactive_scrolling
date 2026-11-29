"""Temporal filters for screen-space gaze (Brief 011, CP 67.5).

Raw per-frame estimates are dominated by landmark noise (synthetic benchmark: a few hundred
pixels per frame, under a hundred once a fixation is averaged), while real eye movements
alternate between fixations (still) and saccades (jumps within tens of milliseconds). Every
filter takes ``update(t_s, point_or_None)`` and returns the filtered point or ``None``;
``reset()`` forgets the history. A gap longer than ``max_gap_s`` resets the filter so two
unrelated observations are never blended across a tracking interruption.

Candidates (compared in GAZE_BENCHMARK_011.md): exponential moving average, median of the
last samples, One Euro, a constant-velocity Kalman filter and a fixation-adaptive filter (the
selected one: strong averaging while the point stays put, an immediate restart when a jump
larger than the noise is confirmed by a second sample).
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field, replace

from interactive_scrolling.gaze.features import GazeFeatures

Point = tuple[float, float]


@dataclass
class _Base:
    max_gap_s: float = 0.35
    _last_t: float | None = field(default=None, init=False)

    def reset(self) -> None:
        self._last_t = None
        self._reset()

    def _reset(self) -> None:  # pragma: no cover - overridden
        pass

    def update(self, t: float, point: Point | None) -> Point | None:
        if point is None:
            if self._last_t is not None and t - self._last_t > self.max_gap_s:
                self.reset()
            return None
        if self._last_t is not None and t - self._last_t > self.max_gap_s:
            self.reset()
        dt = 0.0 if self._last_t is None else max(1e-3, t - self._last_t)
        self._last_t = t
        return self._step(dt, point)

    def _step(self, dt: float, point: Point) -> Point:  # pragma: no cover - overridden
        return point


@dataclass
class NoFilter(_Base):
    name: str = "none"

    def _step(self, dt: float, point: Point) -> Point:
        return point


@dataclass
class EmaFilter(_Base):
    tau_s: float = 0.25
    name: str = "EMA"
    _state: Point | None = field(default=None, init=False)

    def _reset(self) -> None:
        self._state = None

    def _step(self, dt: float, point: Point) -> Point:
        if self._state is None:
            self._state = point
        else:
            a = 1.0 - math.exp(-dt / self.tau_s)
            self._state = (
                self._state[0] + a * (point[0] - self._state[0]),
                self._state[1] + a * (point[1] - self._state[1]),
            )
        return self._state


@dataclass
class MedianFilter(_Base):
    size: int = 7
    name: str = "median"
    _window: deque = field(default_factory=deque, init=False)

    def _reset(self) -> None:
        self._window.clear()

    def _step(self, dt: float, point: Point) -> Point:
        self._window.append(point)
        while len(self._window) > self.size:
            self._window.popleft()
        xs = sorted(p[0] for p in self._window)
        ys = sorted(p[1] for p in self._window)
        return xs[len(xs) // 2], ys[len(ys) // 2]


@dataclass
class OneEuroFilter(_Base):
    min_cutoff: float = 0.4
    beta: float = 0.004
    d_cutoff: float = 1.0
    name: str = "One Euro"
    _x: Point | None = field(default=None, init=False)
    _dx: Point = field(default=(0.0, 0.0), init=False)

    def _reset(self) -> None:
        self._x = None
        self._dx = (0.0, 0.0)

    @staticmethod
    def _alpha(cutoff: float, dt: float) -> float:
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def _step(self, dt: float, point: Point) -> Point:
        if self._x is None:
            self._x = point
            return point
        dx = ((point[0] - self._x[0]) / dt, (point[1] - self._x[1]) / dt)
        ad = self._alpha(self.d_cutoff, dt)
        self._dx = (
            self._dx[0] + ad * (dx[0] - self._dx[0]),
            self._dx[1] + ad * (dx[1] - self._dx[1]),
        )
        speed = math.hypot(*self._dx)
        a = self._alpha(self.min_cutoff + self.beta * speed, dt)
        self._x = (
            self._x[0] + a * (point[0] - self._x[0]),
            self._x[1] + a * (point[1] - self._x[1]),
        )
        return self._x


@dataclass
class KalmanFilter(_Base):
    """Constant-velocity Kalman filter per axis."""

    process: float = 4000.0
    """Acceleration noise (px/s^2)^2 scale."""
    measurement: float = 250.0**2
    name: str = "Kalman (constant velocity)"
    _s: list = field(default_factory=list, init=False)

    def _reset(self) -> None:
        self._s = []

    def _step(self, dt: float, point: Point) -> Point:
        if not self._s:
            self._s = [[point[i], 0.0, [[self.measurement, 0.0], [0.0, 1e6]]] for i in range(2)]
            return point
        out = []
        for i in range(2):
            x, v, p = self._s[i]
            x, v = x + v * dt, v
            q = self.process
            p00 = p[0][0] + dt * (p[1][0] + p[0][1]) + dt * dt * p[1][1] + q * dt**4 / 4
            p01 = p[0][1] + dt * p[1][1] + q * dt**3 / 2
            p11 = p[1][1] + q * dt * dt
            k0 = p00 / (p00 + self.measurement)
            k1 = p01 / (p00 + self.measurement)
            r = point[i] - x
            x, v = x + k0 * r, v + k1 * r
            p = [[(1 - k0) * p00, (1 - k0) * p01], [p01 - k1 * p00, p11 - k1 * p01]]
            self._s[i] = [x, v, p]
            out.append(x)
        return out[0], out[1]


@dataclass
class FixationFilter(_Base):
    """Averages the samples of the current fixation (at most ``window_s``) and starts a new
    fixation on evidence of a saccade:

    * two consecutive samples further than ``jump_px`` from the average (a large saccade,
      detected after two samples), or
    * the mean of the last ``recent`` samples further than ``small_jump`` x ``jump_px`` (a
      smaller saccade, detected with more evidence).

    Both thresholds grow with the measured noise (``noise_scale``: the RMS distance of a
    fixation's samples from their mean, tracked online), so noisy estimates do not restart
    the fixation on noise alone. One outlier alone never moves the point.
    """

    jump_px: float = 260.0
    small_jump: float = 0.6
    recent: int = 4
    window_s: float = 1.0
    noise_scale: bool = True
    name: str = "fixation-adaptive"
    noise_px: float = field(default=0.0, init=False)
    """Current estimate of the per-sample noise (RMS distance from the fixation mean)."""
    _samples: deque = field(default_factory=deque, init=False)
    _pending: Point | None = field(default=None, init=False)
    _last: deque = field(default_factory=deque, init=False)
    _t: float = field(default=0.0, init=False)

    def _reset(self) -> None:
        self._samples.clear()
        self._last.clear()
        self._pending = None
        self._t = 0.0

    @staticmethod
    def _avg(points) -> Point:  # type: ignore[no-untyped-def]
        points = list(points)
        n = len(points)
        return (sum(p[0] for p in points) / n, sum(p[1] for p in points) / n)

    def _restart(self, points: list[Point]) -> Point:
        self._samples.clear()
        for p in points:
            self._samples.append((self._t, p))
        self._pending = None
        self._last.clear()
        return self._avg(points)

    def _thresholds(self) -> tuple[float, float]:
        jump = self.jump_px
        small = self.small_jump * self.jump_px
        if self.noise_scale and self.noise_px > 0:
            jump = max(jump, 1.2 * self.noise_px)
            small = max(small, self.noise_px)
        return jump, small

    def _step(self, dt: float, point: Point) -> Point:
        self._t += dt
        self._last.append(point)
        while len(self._last) > self.recent:
            self._last.popleft()
        if not self._samples:
            self._samples.append((self._t, point))
            return point
        mean = self._avg(p for _, p in self._samples)
        jump, small = self._thresholds()
        distance = math.dist(point, mean)
        if distance > jump:
            if self._pending is not None and math.dist(point, self._pending) <= jump:
                return self._restart([self._pending, point])
            self._pending = point
            return mean
        self._pending = None
        if len(self._last) == self.recent:
            recent = self._avg(self._last)
            if math.dist(recent, mean) > small:
                return self._restart(list(self._last))
        if len(self._samples) >= 3:
            # Noise estimate from samples that belong to the fixation (slow EMA of d^2).
            sq = self.noise_px**2 if self.noise_px else distance**2
            self.noise_px = math.sqrt(sq + 0.05 * (distance**2 - sq))
        self._samples.append((self._t, point))
        while self._samples and self._t - self._samples[0][0] > self.window_s:
            self._samples.popleft()
        return self._avg(p for _, p in self._samples)


def default_filter() -> FixationFilter:
    return FixationFilter(jump_px=350.0)


@dataclass
class HeadSmoother:
    """Smooths the slowly changing head inputs (yaw, pitch, roll, face position and scale) with
    an exponential average before the gaze ray is computed; the fast iris offsets are left
    untouched. Heads move slowly compared with saccades, so this removes head-angle noise
    without delaying eye movements (Brief 011 candidate, adopted)."""

    tau_s: float = 0.3
    max_gap_s: float = 0.35
    _state: tuple[float, ...] | None = field(default=None, init=False)
    _last_t: float | None = field(default=None, init=False)

    def reset(self) -> None:
        self._state = None
        self._last_t = None

    def update(self, t: float, f: GazeFeatures) -> GazeFeatures:
        values = (f.yaw, f.pitch, f.roll, f.face_x, f.face_y, f.face_scale)
        if self._state is None or self._last_t is None or t - self._last_t > self.max_gap_s:
            self._state = values
        else:
            a = 1.0 - math.exp(-max(1e-3, t - self._last_t) / self.tau_s)
            self._state = tuple(s + a * (v - s) for s, v in zip(self._state, values, strict=True))
        self._last_t = t
        yaw, pitch, roll, fx, fy, scale = self._state
        return replace(f, yaw=yaw, pitch=pitch, roll=roll, face_x=fx, face_y=fy, face_scale=scale)


@dataclass
class ConfirmedOneEuroFilter(OneEuroFilter):
    """Gaze Engine 2.0 filter (Brief 012): One Euro smoothing with one-sample outlier
    confirmation.

    On the Director's recordings the Brief 011 fixation filter added about 60-90 ms to every
    gaze transition, while the per-observation noise was smaller than in the simulation; One
    Euro smoothing added almost no delay. A sample further than ``jump_px`` from the current
    point is held back until the next sample confirms it (lies within ``jump_px`` of it): a
    real saccade then restarts the filter at the new place one observation later, a single
    landmark glitch (a blink frame, a mis-detected iris) is dropped and never moves the point.
    """

    jump_px: float = 250.0
    name: str = "confirmed One Euro"
    _pending: Point | None = field(default=None, init=False)

    def _reset(self) -> None:
        super()._reset()
        self._pending = None

    def _step(self, dt: float, point: Point) -> Point:
        if self._x is not None and math.dist(point, self._x) > self.jump_px:
            pending = self._pending
            if pending is not None and math.dist(point, pending) <= self.jump_px:
                super()._reset()
                self._pending = None
                return super()._step(dt, ((point[0] + pending[0]) / 2, (point[1] + pending[1]) / 2))
            self._pending = point
            return self._x
        self._pending = None
        return super()._step(dt, point)


def engine2_filter() -> OneEuroFilter:
    """Gaze Engine 2.0 filter (Brief 012): One Euro smoothing. On the Director's recordings it
    lowered the jitter of held dots like the Brief 011 fixation filter but added no measurable
    delay to gaze transitions (the fixation filter added 60-80 ms, the confirmed variant 65-80
    ms); blinks and out-of-range inputs are removed before the filter."""
    return OneEuroFilter(min_cutoff=0.6, beta=0.01)
