"""Gaze Engine 2.0 estimator: a calibrated ridge mapping chosen separately per screen axis.

Brief 012 measured the Brief 011 estimators on the Director's real recordings and found the
two screen axes behave differently (``docs/benchmarks/GAZE_BENCHMARK_012.md``):

* horizontal gaze is carried well by the iris offset along the eye (both eyes separately),
  with head yaw and face position compensating head movement;
* vertical gaze is weak: the lid-relative iris offset barely changes (the lids follow the eye),
  and the useful signals are the lid aperture / blink score (the lids close when looking
  down), the iris position relative to the eye corners and head pitch.

So each axis has its own small feature set and its own ridge regression on standardized
features. The feature set and the ridge strength are chosen by leave-one-target-out
cross-validation **on the calibration samples only**, scored at fixation level (the mean
prediction per calibration dot). Every calibration dot counts equally, however many samples
it contributed, and the head-sweep samples (one dot, the head moving) are always part of the
training data, so the head terms are learned from head movement with the gaze held still.

Only coefficients are stored; never samples.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

from interactive_scrolling.gaze.features import GazeFeatures

BASE = (
    "ohR", "ovR", "opR", "ohL", "ovL", "opL",
    "yaw", "pitch", "roll", "fx", "fy", "sc",
    "cvR", "apR", "irR", "lhR", "lvR",
    "cvL", "apL", "irL", "lhL", "lvL",
)  # fmt: skip
"""Per-observation inputs. o = iris offset (h along, v across relative to the lids, p = openness
from the blink score); cv / ap / ir / lh / lv = corner-relative vertical offset, lid aperture,
iris radius, look-direction blendshapes (Brief 012 eye details; NaN when not recorded)."""
_INDEX = {name: i for i, name in enumerate(BASE)}
_MEANS = ("oh", "ov", "op", "cv", "ap", "ir", "lh", "lv")
"""Derived names: the mean of the right and left eye value."""

RIDGE_GRID = (0.03, 0.3, 3.0, 30.0)
PARSIMONY = 0.85
RANGE_MARGIN = 0.5
"""How far (in calibrated input widths) an input may lie beyond its calibrated range."""
"""Ridge strengths (standardized features, every calibration dot weighted 1)."""


def base_row(f: GazeFeatures) -> list[float]:
    nan = math.nan
    rd, ld = f.right_detail, f.left_detail
    r_extra = [rd.corner_v, rd.aperture, rd.iris_radius, rd.look_h, rd.look_v] if rd else [nan] * 5
    l_extra = [ld.corner_v, ld.aperture, ld.iris_radius, ld.look_h, ld.look_v] if ld else [nan] * 5
    return [
        f.right.offset_h, f.right.offset_v, f.right.openness,
        f.left.offset_h, f.left.offset_v, f.left.openness,
        f.yaw, f.pitch, f.roll, f.face_x, f.face_y, f.face_scale,
        *r_extra, *l_extra,
    ]  # fmt: skip


def base_matrix(features: Sequence[GazeFeatures]) -> np.ndarray:
    return np.array([base_row(f) for f in features], dtype=float).reshape(-1, len(BASE))


def columns(base: np.ndarray, names: Sequence[str]) -> np.ndarray:
    """Model inputs by name from ``base_matrix`` rows."""
    out = []
    for name in names:
        if name in _INDEX:
            out.append(base[:, _INDEX[name]])
        elif name in _MEANS:
            out.append((base[:, _INDEX[name + "R"]] + base[:, _INDEX[name + "L"]]) / 2)
        else:
            raise KeyError(f"unknown gaze feature {name!r}")
    return np.stack(out, axis=1) if out else np.zeros((len(base), 0))


def available(base: np.ndarray, names: Sequence[str]) -> bool:
    """Whether every sample has every named input (Brief 011 recordings lack the details)."""
    return bool(len(base)) and bool(np.isfinite(columns(base, names)).all())


def _weights(groups: np.ndarray, sweep_group: int | None, sweep_weight: float) -> np.ndarray:
    w = np.ones(len(groups), dtype=float)
    for g in np.unique(groups):
        sel = groups == g
        w[sel] = (sweep_weight if g == sweep_group else 1.0) / sel.sum()
    return w


def _solve(a: np.ndarray, y: np.ndarray, w: np.ndarray, ridge: float) -> np.ndarray:
    penalty = ridge * np.eye(a.shape[1])
    penalty[0, 0] = 0.0  # the intercept is not shrunk
    aw = a * w[:, None]
    return np.linalg.solve(a.T @ aw + penalty, aw.T @ y)


@dataclass
class AxisRidge:
    """One screen axis: ridge regression on standardized named inputs."""

    names: tuple[str, ...]
    ridge: float = 0.3
    mean: np.ndarray | None = None
    std: np.ndarray | None = None
    coef: np.ndarray | None = None
    lo: np.ndarray | None = None
    hi: np.ndarray | None = None
    """The calibrated input range (2nd and 98th percentile of the calibration samples)."""

    def _design(self, base: np.ndarray) -> np.ndarray:
        assert self.mean is not None
        assert self.std is not None
        z = (columns(base, self.names) - self.mean) / self.std
        return np.concatenate([np.ones((len(base), 1)), z], axis=1)

    def fit(self, base: np.ndarray, y: np.ndarray, w: np.ndarray) -> AxisRidge:
        x = columns(base, self.names)
        self.mean = np.average(x, axis=0, weights=w)
        self.std = np.sqrt(np.average((x - self.mean) ** 2, axis=0, weights=w)) + 1e-6
        self.coef = _solve(self._design(base), y, w, self.ridge)
        self.lo, self.hi = np.percentile(x, 2, axis=0), np.percentile(x, 98, axis=0)
        return self

    def in_range(self, base: np.ndarray, margin: float) -> np.ndarray:
        """Per row: every input within the calibrated range widened by ``margin`` x its
        width (beyond it the mapping extrapolates: a partly closed eye, a turned head)."""
        if self.lo is None or self.hi is None:
            return np.ones(len(base), dtype=bool)
        x = columns(base, self.names)
        span = np.maximum(self.hi - self.lo, 1e-6)
        return np.all((x >= self.lo - margin * span) & (x <= self.hi + margin * span), axis=1)

    def predict(self, base: np.ndarray) -> np.ndarray:
        assert self.coef is not None
        return self._design(base) @ self.coef

    def to_dict(self) -> dict:
        assert self.mean is not None
        assert self.std is not None
        assert self.coef is not None
        return {
            "names": list(self.names),
            "ridge": self.ridge,
            "mean": self.mean.tolist(),
            "std": self.std.tolist(),
            "coef": self.coef.tolist(),
            "lo": None if self.lo is None else self.lo.tolist(),
            "hi": None if self.hi is None else self.hi.tolist(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> AxisRidge:
        return cls(
            names=tuple(str(n) for n in data["names"]),
            ridge=float(data["ridge"]),
            mean=np.array(data["mean"], dtype=float),
            std=np.array(data["std"], dtype=float),
            coef=np.array(data["coef"], dtype=float),
            lo=None if data.get("lo") is None else np.array(data["lo"], dtype=float),
            hi=None if data.get("hi") is None else np.array(data["hi"], dtype=float),
        )


X_CANDIDATES: tuple[tuple[str, ...], ...] = (
    ("ohR", "ohL"),
    ("ohR", "ohL", "lh"),
)
"""Horizontal input sets, simple to rich. On the Brief 012 development recordings the per-eye
iris offsets carried the horizontal gaze, and adding head yaw and face position made the
evaluation error worse (63 -> 118 px in the head-movement recording) although the calibration's
own cross-validation preferred them, so head terms are not used. The second set adds the face
model's look-direction blendshapes (Brief 012 eye details, when recorded)."""
Y_CANDIDATES: tuple[tuple[str, ...], ...] = (
    ("op", "ov"),
    ("cv", "ap", "op", "ov"),
    ("cv", "ap", "lv", "op", "ov"),
)
"""Vertical input sets, simple to rich: blink-score openness and the lid-relative offset (the
best pair on the development recordings), then the Brief 012 eye details - corner-relative
iris position, lid aperture and the look-down / look-up blendshapes - considered only when
every calibration sample has them."""


def loto_axis(
    base: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    names: tuple[str, ...],
    ridge: float,
    sweep_group: int | None,
    sweep_weight: float,
) -> float:
    """Leave-one-target-out error of one axis at fixation level (median over dots of the
    distance between the dot and the mean prediction of its samples)."""
    errors = []
    for g in np.unique(groups):
        if g == sweep_group:
            continue
        train = groups != g
        w = _weights(groups[train], sweep_group, sweep_weight)
        model = AxisRidge(names, ridge).fit(base[train], y[train], w)
        errors.append(abs(float(np.mean(model.predict(base[~train]))) - float(y[~train][0])))
    return float(np.median(errors)) if errors else math.inf


def select_axis(
    base: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    candidates: Sequence[tuple[str, ...]],
    sweep_group: int | None,
    sweep_weight: float,
) -> tuple[tuple[str, ...], float, float]:
    """(inputs, ridge, cross-validated error) by leave-one-target-out error, preferring the
    simpler choice: candidates are ordered from simple to rich, and a richer input set (or a
    weaker regularization) replaces the current choice only when it lowers the error by more
    than ``PARSIMONY`` - with 9 calibration dots small differences are noise."""
    best: tuple[float, tuple[str, ...], float] | None = None
    for names in candidates:
        if not available(base, names):
            continue
        for ridge in sorted(RIDGE_GRID, reverse=True):
            err = loto_axis(base, y, groups, names, ridge, sweep_group, sweep_weight)
            if best is None or err < best[0] * PARSIMONY:
                best = (err, names, ridge)
    if best is None:
        raise ValueError("no usable gaze inputs in the calibration samples")
    return best[1], best[2], best[0]


@dataclass
class AxisModel:
    """Gaze Engine 2.0 estimator (``kind`` "axis"): one ``AxisRidge`` per screen axis."""

    x_candidates: tuple[tuple[str, ...], ...] = X_CANDIDATES
    y_candidates: tuple[tuple[str, ...], ...] = Y_CANDIDATES
    sweep_group: int | None = 9
    """Group id of the head-sweep samples (never left out in cross-validation)."""
    sweep_weight: float = 2.0
    """The sweep counts like this many calibration dots."""
    range_margin: float | None = RANGE_MARGIN
    x: AxisRidge | None = None
    y: AxisRidge | None = None
    cv_px: tuple[float, float] = (math.nan, math.nan)
    name: str = field(default="per-axis calibrated ridge (Gaze Engine 2.0)")

    def fit(self, features: list[GazeFeatures], targets: np.ndarray, groups: np.ndarray) -> None:
        base = base_matrix(features)
        targets = np.asarray(targets, dtype=float)
        groups = np.asarray(groups)
        sweep = self.sweep_group if self.sweep_group in set(groups.tolist()) else None
        w = _weights(groups, sweep, self.sweep_weight)
        xn, xr, xe = select_axis(
            base, targets[:, 0], groups, self.x_candidates, sweep, self.sweep_weight
        )
        yn, yr, ye = select_axis(
            base, targets[:, 1], groups, self.y_candidates, sweep, self.sweep_weight
        )
        self.x = AxisRidge(xn, xr).fit(base, targets[:, 0], w)
        self.y = AxisRidge(yn, yr).fit(base, targets[:, 1], w)
        self.cv_px = (xe, ye)

    def predict_many(self, features: list[GazeFeatures], checked: bool = True) -> np.ndarray:
        """Screen points; NaN rows where an input is missing or (``checked``) outside the
        calibrated range."""
        assert self.x is not None
        assert self.y is not None
        base = base_matrix(features)
        out = np.stack([self.x.predict(base), self.y.predict(base)], axis=1)
        if checked and self.range_margin is not None:
            ok = self.x.in_range(base, self.range_margin) & self.y.in_range(base, self.range_margin)
            out[~ok] = np.nan
        return np.where(np.isfinite(out), out, np.nan)

    def predict(self, f: GazeFeatures) -> tuple[float, float] | None:
        x, y = self.predict_many([f])[0]
        if not (math.isfinite(x) and math.isfinite(y)):
            return None  # an input this calibration uses is missing
        return float(x), float(y)

    @property
    def inputs(self) -> dict[str, list[str]]:
        return {
            "x": list(self.x.names) if self.x else [],
            "y": list(self.y.names) if self.y else [],
        }

    def to_dict(self) -> dict:
        assert self.x is not None
        assert self.y is not None
        return {
            "kind": "axis",
            "x": self.x.to_dict(),
            "y": self.y.to_dict(),
            "cv_px": list(self.cv_px),
        }

    @classmethod
    def from_dict(cls, data: dict) -> AxisModel:
        cv = data.get("cv_px") or [math.nan, math.nan]
        return cls(
            x=AxisRidge.from_dict(data["x"]),
            y=AxisRidge.from_dict(data["y"]),
            cv_px=(float(cv[0]), float(cv[1])),
        )
