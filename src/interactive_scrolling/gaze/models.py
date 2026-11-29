"""Gaze estimators: calibrated mappings from ``GazeFeatures`` to screen coordinates.

Candidates (Brief 011, CP 67.3), compared in ``docs/benchmarks/GAZE_BENCHMARK_011.md``:

* ``GeometricModel`` (A): the existing head-plus-iris direction (degrees), turned into a screen
  offset with the distance taken from the face scale; per axis only a gain and an offset are
  calibrated. Few parameters, so little calibration data is needed.
* ``RidgeModel`` (B, C): linear (B) or limited quadratic (C) ridge regression on standardized
  features, with the regularization chosen by leave-one-target-out cross-validation *on the
  calibration samples only*. Optionally with face position and scale (head translation).
* ``BinocularModel``: one ridge model per eye, combined by eye openness, with single-eye
  fallback and disagreement rejection (CP 67.4).
* ``RegionModel`` (D): nearest calibration target in standardized feature space - a 3 x 3
  screen-region estimate without continuous coordinates.

Every model is plain numbers (coefficients) that can be saved; no samples are kept.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from interactive_scrolling.gaze.features import GazeFeatures

RIDGE_GRID = (0.01, 0.1, 1.0, 10.0)


def _design(x: np.ndarray, quadratic: bool) -> np.ndarray:
    columns = [np.ones(len(x)), *x.T]
    if quadratic:
        columns += [x[:, 0] ** 2, x[:, 1] ** 2, x[:, 0] * x[:, 1]]
    return np.stack(columns, axis=1)


def _solve(a: np.ndarray, y: np.ndarray, ridge: float) -> np.ndarray:
    penalty = ridge * np.eye(a.shape[1])
    penalty[0, 0] = 0.0  # the intercept is not shrunk
    return np.linalg.solve(a.T @ a + penalty, a.T @ y)


@dataclass
class RidgeModel:
    eye: str = "both"
    position: bool = True
    quadratic: bool = False
    ridge: float | None = None
    """None: chosen by cross-validation over calibration targets."""
    mean: np.ndarray | None = None
    std: np.ndarray | None = None
    coef: np.ndarray | None = None

    @property
    def name(self) -> str:
        kind = "quadratic" if self.quadratic else "affine"
        return f"{kind}{'+position' if self.position else ''}" + (
            "" if self.eye == "both" else f" ({self.eye} eye)"
        )

    def _x(self, features: list[GazeFeatures]) -> np.ndarray:
        return np.array([f.vector(self.eye, self.position) for f in features])

    def fit(self, features: list[GazeFeatures], targets: np.ndarray, groups: np.ndarray) -> None:
        x = self._x(features)
        self.mean = x.mean(axis=0)
        self.std = x.std(axis=0) + 1e-6
        z = (x - self.mean) / self.std
        a = _design(z, self.quadratic)
        ridge = self.ridge
        if ridge is None:
            ridge = _cross_validate(a, targets, groups)
        self.ridge = ridge
        self.coef = _solve(a, targets, ridge)

    def predict_many(self, features: list[GazeFeatures]) -> np.ndarray:
        assert self.coef is not None
        assert self.mean is not None
        assert self.std is not None
        z = (self._x(features) - self.mean) / self.std
        return _design(z, self.quadratic) @ self.coef

    def predict(self, f: GazeFeatures) -> tuple[float, float] | None:
        x, y = self.predict_many([f])[0]
        return float(x), float(y)

    def to_dict(self) -> dict:
        return {
            "kind": "ridge",
            "eye": self.eye,
            "position": self.position,
            "quadratic": self.quadratic,
            "ridge": self.ridge,
            "mean": None if self.mean is None else self.mean.tolist(),
            "std": None if self.std is None else self.std.tolist(),
            "coef": None if self.coef is None else self.coef.tolist(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> RidgeModel:
        return cls(
            eye=data["eye"],
            position=bool(data["position"]),
            quadratic=bool(data["quadratic"]),
            ridge=float(data["ridge"]),
            mean=np.array(data["mean"], dtype=float),
            std=np.array(data["std"], dtype=float),
            coef=np.array(data["coef"], dtype=float),
        )


def _cross_validate(a: np.ndarray, y: np.ndarray, groups: np.ndarray) -> float:
    """Ridge strength with the smallest leave-one-target-out error on calibration data."""
    unique = np.unique(groups)
    if len(unique) < 4:
        return 1.0
    best, best_err = 1.0, math.inf
    for ridge in RIDGE_GRID:
        errors = []
        for g in unique:
            train, test = groups != g, groups == g
            coef = _solve(a[train], y[train], ridge)
            errors.append(np.linalg.norm(a[test] @ coef - y[test], axis=1))
        err = float(np.median(np.concatenate(errors)))
        if err < best_err:
            best, best_err = ridge, err
    return best


@dataclass
class GeometricModel:
    """Candidate A: screen offset = gain * tan(head + iris angle) * distance + offset, with the
    distance proportional to 1 / face scale. Two parameters per axis."""

    coef_x: np.ndarray | None = None
    coef_y: np.ndarray | None = None
    name: str = "geometric (gain + offset)"

    @staticmethod
    def _terms(f: GazeFeatures) -> tuple[float, float]:
        e = f.estimate
        assert e is not None
        distance = 1.0 / max(f.face_scale, 1e-3)
        return (
            math.tan(math.radians(e.gaze_yaw_deg)) * distance,
            math.tan(math.radians(e.gaze_pitch_deg)) * distance,
        )

    def fit(self, features: list[GazeFeatures], targets: np.ndarray, groups: np.ndarray) -> None:
        del groups
        terms = np.array([self._terms(f) for f in features])
        ax = np.stack([np.ones(len(terms)), terms[:, 0]], axis=1)
        ay = np.stack([np.ones(len(terms)), terms[:, 1]], axis=1)
        self.coef_x = np.linalg.lstsq(ax, targets[:, 0], rcond=None)[0]
        self.coef_y = np.linalg.lstsq(ay, targets[:, 1], rcond=None)[0]

    def predict(self, f: GazeFeatures) -> tuple[float, float] | None:
        assert self.coef_x is not None
        assert self.coef_y is not None
        tx, ty = self._terms(f)
        return (
            float(self.coef_x[0] + self.coef_x[1] * tx),
            float(self.coef_y[0] + self.coef_y[1] * ty),
        )

    def predict_many(self, features: list[GazeFeatures]) -> np.ndarray:
        return np.array([self.predict(f) for f in features])


@dataclass
class BinocularModel:
    """One model per eye, combined by openness; one eye alone when the other is unreliable;
    no estimate when the two eyes point at clearly different places."""

    position: bool = True
    quadratic: bool = False
    max_disagreement_px: float = 300.0
    right: RidgeModel = field(default_factory=lambda: RidgeModel(eye="right"))
    left: RidgeModel = field(default_factory=lambda: RidgeModel(eye="left"))

    @property
    def name(self) -> str:
        return f"binocular {'quadratic' if self.quadratic else 'affine'}" + (
            "+position" if self.position else ""
        )

    def fit(self, features: list[GazeFeatures], targets: np.ndarray, groups: np.ndarray) -> None:
        self.right = RidgeModel("right", self.position, self.quadratic)
        self.left = RidgeModel("left", self.position, self.quadratic)
        self.right.fit(features, targets, groups)
        self.left.fit(features, targets, groups)

    def predict(self, f: GazeFeatures) -> tuple[float, float] | None:
        r = np.array(self.right.predict(f))
        left = np.array(self.left.predict(f))
        wr, wl = max(0.0, f.right.openness - 0.3), max(0.0, f.left.openness - 0.3)
        if wr == 0 and wl == 0:
            return None
        if np.linalg.norm(r - left) > self.max_disagreement_px:
            if min(wr, wl) > 0.4:
                return None  # both eyes look reliable but disagree: unknown
            return tuple((r if wr > wl else left).tolist())  # type: ignore[return-value]
        point = (wr * r + wl * left) / (wr + wl)
        return float(point[0]), float(point[1])

    def predict_many(self, features: list[GazeFeatures]) -> np.ndarray:
        out = []
        for f in features:
            p = self.predict(f)
            out.append(p if p is not None else (math.nan, math.nan))
        return np.array(out)


@dataclass
class RegionModel:
    """Candidate D: the nearest calibration target (3 x 3 grid) in standardized feature space."""

    position: bool = True
    mean: np.ndarray | None = None
    std: np.ndarray | None = None
    centroids: np.ndarray | None = None
    labels: np.ndarray | None = None
    name: str = "region (nearest target)"

    def fit(self, features: list[GazeFeatures], targets: np.ndarray, groups: np.ndarray) -> None:
        x = np.array([f.vector("both", self.position) for f in features])
        self.mean, self.std = x.mean(axis=0), x.std(axis=0) + 1e-6
        z = (x - self.mean) / self.std
        ids = np.unique(groups)
        self.centroids = np.array([z[groups == g].mean(axis=0) for g in ids])
        self.labels = np.array([targets[groups == g].mean(axis=0) for g in ids])

    def predict(self, f: GazeFeatures) -> tuple[float, float] | None:
        assert self.centroids is not None
        assert self.labels is not None
        assert self.mean is not None
        assert self.std is not None
        z = (f.vector("both", self.position) - self.mean) / self.std
        index = int(np.argmin(np.linalg.norm(self.centroids - z, axis=1)))
        x, y = self.labels[index]
        return float(x), float(y)

    def predict_many(self, features: list[GazeFeatures]) -> np.ndarray:
        return np.array([self.predict(f) for f in features])


IPD_CM = 6.3
"""Average adult distance between the eye centres (anthropometric prior, about +-0.4 cm)."""
FOCAL_PRIOR = 0.75
"""Webcam focal length in image widths (about 67 degrees horizontal field of view; laptop
webcams are typically 60-78 degrees)."""
IRIS_RADIUS_EYE_WIDTHS = 0.42
GAIN_GRID = tuple(round(0.5 + 0.1 * i, 2) for i in range(21))


def _asin_deg(offset_eye_widths: np.ndarray) -> np.ndarray:
    return np.degrees(np.arcsin(np.clip(offset_eye_widths / IRIS_RADIUS_EYE_WIDTHS, -1, 1)))


@dataclass
class PhysicalModel:
    """Candidate P: screen intersection of a reconstructed gaze ray (Brief 011).

    From the face: the eye midpoint's position relative to the camera axis and its distance,
    both from the face scale with an average interpupillary distance; the direction = head
    angle + ``k`` x the iris rotation. The ray is intersected with the screen plane and
    converted to pixels with the screen's physical pixel density. Calibrated per axis: an
    offset (camera position, kappa) and the iris gain ``k`` (eyeball size, eyelid effects);
    head translation, distance and head rotation are handled by the geometry, not learned
    from a calibration in which the head barely moves.
    """

    px_per_cm: float = 37.8
    focal: float = FOCAL_PRIOR
    k_x: float = 1.0
    k_y: float = 1.0
    a_x: float = 0.0
    a_y: float = 0.0
    name: str = "physical ray (offset + iris gain)"

    def _rays(self, features: list[GazeFeatures]) -> tuple[np.ndarray, ...]:
        s = np.array([max(f.face_scale, 1e-3) for f in features])
        fx = np.array([f.face_x for f in features])
        fy = np.array([f.face_y for f in features])
        aspect = np.array([f.image_aspect for f in features])
        oh = np.array([(f.right.offset_h + f.left.offset_h) / 2 for f in features])
        ov = np.array([(f.right.offset_v + f.left.offset_v) / 2 for f in features])
        yaw = np.array([f.yaw for f in features])
        pitch = np.array([f.pitch for f in features])
        distance = IPD_CM * self.focal / s
        ex = (fx - 0.5) * IPD_CM / s
        ey = (fy - 0.5) * aspect * IPD_CM / s
        return distance, ex, ey, yaw, pitch, _asin_deg(oh), _asin_deg(-ov)

    def _screen(self, rays: tuple[np.ndarray, ...], k_x: float, k_y: float) -> np.ndarray:
        distance, ex, ey, yaw, pitch, iris_yaw, iris_pitch = rays
        # Camera image: x right (the user's left), y down. Gaze yaw is positive towards the
        # user's left, pitch positive upwards.
        x_cm = ex + distance * np.tan(np.radians(yaw + k_x * iris_yaw))
        y_cm = ey - distance * np.tan(np.radians(pitch + k_y * iris_pitch))
        # The camera faces the user: the user's screen x grows opposite to image x.
        return np.stack([-x_cm * self.px_per_cm, y_cm * self.px_per_cm], axis=1)

    def _fit_axis(self, rays: tuple[np.ndarray, ...], targets: np.ndarray, axis: int) -> float:
        best = (math.inf, 1.0)
        for k in GAIN_GRID:
            raw = self._screen(rays, k, k)[:, axis]
            offset = np.median(targets[:, axis] - raw)
            err = float(np.median(np.abs(raw + offset - targets[:, axis])))
            if err < best[0]:
                best = (err, k)
        return best[1]

    def fit(self, features: list[GazeFeatures], targets: np.ndarray, groups: np.ndarray) -> None:
        del groups
        rays = self._rays(features)
        self.k_x = self._fit_axis(rays, targets, 0)
        self.k_y = self._fit_axis(rays, targets, 1)
        raw = self._screen(rays, self.k_x, self.k_y)
        self.a_x = float(np.median(targets[:, 0] - raw[:, 0]))
        self.a_y = float(np.median(targets[:, 1] - raw[:, 1]))

    def predict_many(self, features: list[GazeFeatures]) -> np.ndarray:
        raw = self._screen(self._rays(features), self.k_x, self.k_y)
        return raw + np.array([self.a_x, self.a_y])

    def predict(self, f: GazeFeatures) -> tuple[float, float] | None:
        x, y = self.predict_many([f])[0]
        return float(x), float(y)

    def to_dict(self) -> dict:
        return {
            "kind": "physical",
            "px_per_cm": self.px_per_cm,
            "focal": self.focal,
            "k_x": self.k_x,
            "k_y": self.k_y,
            "a_x": self.a_x,
            "a_y": self.a_y,
        }

    @classmethod
    def from_dict(cls, data: dict) -> PhysicalModel:
        return cls(
            px_per_cm=float(data["px_per_cm"]),
            focal=float(data["focal"]),
            k_x=float(data["k_x"]),
            k_y=float(data["k_y"]),
            a_x=float(data["a_x"]),
            a_y=float(data["a_y"]),
        )


def model_from_dict(data: dict):  # type: ignore[no-untyped-def]
    """A saved model: ``axis`` (Gaze Engine 2.0), ``ridge`` or ``physical`` (Brief 011)."""
    kind = data.get("kind")
    if kind == "axis":
        from interactive_scrolling.gaze.axis_model import AxisModel

        return AxisModel.from_dict(data)
    if kind == "ridge":
        return RidgeModel.from_dict(data)
    if kind == "physical":
        return PhysicalModel.from_dict(data)
    raise ValueError(f"unknown gaze model {kind!r}")
