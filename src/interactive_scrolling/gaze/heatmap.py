"""Gaze heatmap in normalized video coordinates (Brief 011, M71).

A grid of 27 x 48 cells (the 9:16 Short) accumulates *estimated viewing time*: each
valid observation inside the video adds its elapsed time (clamped to ``MAX_DT_S`` so a pause in
observations cannot add a large invalid jump), spread with a Gaussian kernel whose width
follows the estimate's uncertainty (never narrower than ``MIN_SIGMA`` of the video size). The
kernel, not the grid, sets the spatial precision: the grid is only fine enough to draw the
broad kernel smoothly (Brief 011 review: 9 x 16 cells looked blocky when scaled up).
Observations outside the video or without a valid estimate add nothing.

Modes:

* ``short`` - the current Short: cleared when a *different* Short is verified by the browser
  (its video identity changes), not on a recognized swipe;
* ``recent`` - recent viewing: older time decays with a half-life of ``HALF_LIFE_S``.

A heatmap is estimated viewing positions, not attention, interest or understanding; a Short
changes over time, so it cannot say which object was looked at. Nothing is stored on disk.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import numpy as np

COLS, ROWS = 27, 48
MAX_DT_S = 0.2
MIN_SIGMA = 0.08
"""Kernel standard deviation as a share of the video width (and height, separately scaled)."""
DEFAULT_SIGMA = 0.15
"""Without a measured accuracy: the synthetic benchmark's fixation-level error (0.13-0.15 of
the video size, GAZE_BENCHMARK_011.md)."""
HALF_LIFE_S = 20.0
LOW_CUTOFF = 0.12
"""Densities below this share of the peak are not drawn."""
MAX_ALPHA = 230


@dataclass
class Heatmap:
    mode: str = "short"
    sigma: float = DEFAULT_SIGMA
    grid: np.ndarray = field(default_factory=lambda: np.zeros((ROWS, COLS)))
    total_s: float = 0.0
    context: str | None = None
    version: int = 0
    """Increases with every change (renderers redraw only when it changed)."""
    _last_t: float | None = None
    _xs: np.ndarray = field(default_factory=lambda: (np.arange(COLS) + 0.5) / COLS)
    _ys: np.ndarray = field(default_factory=lambda: (np.arange(ROWS) + 0.5) / ROWS)

    def reset(self, context: str | None = None) -> None:
        self.grid[:] = 0.0
        self.total_s = 0.0
        self.context = context
        self._last_t = None
        self.version += 1

    def set_context(self, context: str | None) -> bool:
        """The verified Short changed: in ``short`` mode the old Short's data is cleared.
        Returns True when a reset happened."""
        if context == self.context:
            return False
        if self.mode == "short":
            self.reset(context)
            return True
        self.context = context
        self._last_t = None
        return False

    def set_uncertainty(self, video_relative_error: float | None) -> None:
        if video_relative_error is None:
            self.sigma = DEFAULT_SIGMA
        else:
            self.sigma = max(MIN_SIGMA, float(video_relative_error))

    def add(self, t: float, u: float | None, v: float | None) -> None:
        """One observation at time ``t``: a point inside the video, or ``None`` (invalid or
        outside) which only advances time."""
        dt = 0.0 if self._last_t is None else min(MAX_DT_S, max(0.0, t - self._last_t))
        self._last_t = t
        if self.mode == "recent" and dt > 0 and self.total_s > 0:
            factor = 0.5 ** (dt / HALF_LIFE_S)
            self.grid *= factor
            self.total_s *= factor
        if u is None or v is None or not (0.0 <= u <= 1.0 and 0.0 <= v <= 1.0) or dt <= 0:
            return
        gx = np.exp(-0.5 * ((self._xs - u) / self.sigma) ** 2)
        # The Short is 9:16: the same physical spread is a smaller share of its height.
        gy = np.exp(-0.5 * ((self._ys - v) / (self.sigma * 9 / 16)) ** 2)
        kernel = np.outer(gy, gx)
        kernel /= kernel.sum()
        self.grid += dt * kernel
        self.total_s += dt
        self.version += 1

    def normalized(self) -> np.ndarray:
        """Density scaled to a maximum of 1 (0 everywhere when empty)."""
        peak = float(self.grid.max())
        return self.grid / peak if peak > 0 else self.grid.copy()

    def share(self) -> np.ndarray:
        """Density as a share of the accumulated time (sums to 1 when not empty)."""
        total = float(self.grid.sum())
        return self.grid / total if total > 0 else self.grid.copy()


def combined(maps: list[Heatmap]) -> np.ndarray:
    """Participant-normalized combination: each participant's map is scaled to the same total
    before averaging, so a participant observed longer or more often cannot dominate. The
    result is a share of viewing per cell (sums to 1 when any map has data)."""
    shares = [m.share() for m in maps if m.total_s > 0]
    if not shares:
        return np.zeros((ROWS, COLS))
    return np.mean(shares, axis=0)


def peak_cell(grid: np.ndarray) -> tuple[float, float] | None:
    if float(grid.max()) <= 0:
        return None
    r, c = np.unravel_index(int(np.argmax(grid)), grid.shape)
    return (c + 0.5) / COLS, (r + 0.5) / ROWS


STOPS = (
    (0.0, (40, 90, 220)),
    (0.35, (60, 200, 120)),
    (0.6, (240, 220, 60)),
    (0.8, (245, 140, 40)),
    (1.0, (230, 50, 40)),
)


def colour(value: float) -> tuple[int, int, int, int]:
    """Heat colour for a normalized density: transparent -> blue -> green -> yellow -> orange
    -> red, alpha growing with density (applied before the user's opacity)."""
    v = max(0.0, min(1.0, value))
    if v < LOW_CUTOFF:
        return (0, 0, 0, 0)
    for (a, ca), (b, cb) in itertools.pairwise(STOPS):
        if v <= b:
            f = (v - a) / (b - a)
            rgb = tuple(round(ca[i] + f * (cb[i] - ca[i])) for i in range(3))
            # Low densities stay nearly transparent so the Short is not tinted everywhere.
            alpha = round(MAX_ALPHA * ((v - LOW_CUTOFF) / (1 - LOW_CUTOFF)) ** 0.7)
            return (*rgb, alpha)  # type: ignore[return-value]
    return (230, 50, 40, MAX_ALPHA)


def colours(grid: np.ndarray) -> np.ndarray:
    """``colour`` for a whole normalized grid at once (rows x cols x 4, uint8); the heatmap
    image is rebuilt on every change, so this avoids a Python call per cell."""
    v = np.clip(grid, 0.0, 1.0)
    at = np.array([a for a, _ in STOPS])
    rgb = np.stack(
        [np.interp(v, at, np.array([c[i] for _, c in STOPS], dtype=float)) for i in range(3)],
        axis=-1,
    )
    alpha = MAX_ALPHA * (np.clip(v - LOW_CUTOFF, 0.0, None) / (1 - LOW_CUTOFF)) ** 0.7
    out = np.concatenate([rgb, alpha[..., None]], axis=-1)
    out[v < LOW_CUTOFF] = 0
    return np.rint(out).astype(np.uint8)
