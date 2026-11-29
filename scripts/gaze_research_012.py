"""Gaze Engine 2.0 research harness on the Director's real recordings (Brief 012, M78-M80).

Every estimator is calibrated on a recording's own calibration pass (9 dots + head sweep) and
scored only on the other passes of that recording, so no number is a training error. The
recordings are split *by session* (never by adjacent frames):

* ``--dev`` recordings: used while choosing features, filters and parameters;
* ``--final`` recordings: untouched until the end; reported only with ``--final``.

Measurements (each with its denominator and coverage): fixation and per-sample error,
horizontal and vertical error and bias, 3 x 3 screen regions, vertical and horizontal thirds,
errors in units of a full-height 9:16 Short, head-moving and distance passes, blinks,
looking away, transition latency and jitter at the live face rate (15 per second),
calibration strategies (re-using the recorded targets) and cross-session use of a calibration.

Usage::

    python scripts/gaze_research_012.py --dev recordings/gaze/A.json recordings/gaze/B.json
    python scripts/gaze_research_012.py --dev A.json B.json --final C.json --out reports/b12/x

Private recordings stay local; the output contains only aggregate numbers.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from interactive_scrolling.gaze import calibration as cal
from interactive_scrolling.gaze import filters as gf
from interactive_scrolling.gaze.axis_model import (
    AxisModel,
    AxisRidge,
    _weights,
    base_matrix,
)
from interactive_scrolling.gaze.features import GazeFeatures, from_dict
from interactive_scrolling.gaze.models import PhysicalModel, RegionModel, RidgeModel

SETTLE_S = cal.SETTLE_S
SWEEP = 99
"""Group of the head-sweep samples (after every dot index of any protocol)."""
LIVE_RATE_STEP = 2
"""Recordings run at about 30 observations per second, the app's face worker at 15: the
temporal measurements use every second observation."""


# ----------------------------------------------------------------------------- data


@dataclass
class Obs:
    t: float
    step: int
    segment: str
    since: float
    target: tuple[float, float] | None
    features: GazeFeatures | None

    @property
    def valid(self) -> bool:
        return self.features is not None and self.features.valid


@dataclass
class Recording:
    path: Path
    session: str
    note: str
    screen: dict
    obs: list[Obs]

    @property
    def size(self) -> tuple[int, int]:
        return int(self.screen["width"]), int(self.screen["height"])

    @property
    def px_per_cm(self) -> float:
        mm = float(self.screen.get("physical_width_mm") or 0)
        return self.screen["width"] / (mm / 10) if mm > 1 else 37.8

    def seg(self, *names: str, settle: float = 0.0) -> list[Obs]:
        return [o for o in self.obs if o.segment in names and o.since >= settle]


def load(path: Path) -> Recording:
    return from_data(json.loads(path.read_text(encoding="utf-8")), path)


def from_data(data: dict, path: Path) -> Recording:
    obs = []
    for s in data["samples"]:
        f = s.get("features")
        target = tuple(s["target"]) if s.get("target") else None
        obs.append(
            Obs(s["t"], s["step"], s["segment"], s["since_s"], target, from_dict(f) if f else None)
        )
    return Recording(
        path, data.get("session", path.stem), data.get("note", ""), data["screen"], obs
    )


def calibration_set(
    rec: Recording, settle: float = SETTLE_S, steps: set[int] | None = None
) -> tuple[list[GazeFeatures], np.ndarray, np.ndarray]:
    """Valid calibration observations (dots after ``settle``; the sweep as group 9)."""
    feats, targets, groups = [], [], []
    for o in rec.seg("calibration", "calibration_sweep"):
        if not o.valid or o.since < settle or o.target is None:
            continue
        if steps is not None and o.step not in steps:
            continue
        group = SWEEP if o.segment == "calibration_sweep" else o.step
        assert o.features is not None
        feats.append(o.features)
        targets.append(o.target)
        groups.append(group)
    return feats, np.array(targets, dtype=float).reshape(-1, 2), np.array(groups)


# ----------------------------------------------------------------------------- estimators


class Estimator:
    name = "?"

    def fit(self, f: list[GazeFeatures], t: np.ndarray, g: np.ndarray, rec: Recording) -> None:
        raise NotImplementedError

    def predict_many(self, f: list[GazeFeatures]) -> np.ndarray:
        raise NotImplementedError


class B11Physical(Estimator):
    """The shipped Brief 011 pipeline: MAD-cleaned dots + sweep, physical ray."""

    name = "A0 Brief 011 physical ray"

    def fit(self, f, t, g, rec):  # type: ignore[no-untyped-def]
        samples = [cal.Sample(int(gi), tuple(ti), fi) for fi, ti, gi in zip(f, t, g, strict=True)]
        kept, _ = cal.clean([s for s in samples if s.target != SWEEP])
        sweep = [s for s in samples if s.target == SWEEP]
        ff, tt, gg = cal.arrays(kept + sweep)
        self.m = PhysicalModel(px_per_cm=rec.px_per_cm)
        self.m.fit(ff, tt, gg)

    def predict_many(self, f):  # type: ignore[no-untyped-def]
        return self.m.predict_many(f)


class Wrapped(Estimator):
    def __init__(self, name: str, factory) -> None:  # type: ignore[no-untyped-def]
        self.name = name
        self.factory = factory

    def fit(self, f, t, g, rec):  # type: ignore[no-untyped-def]
        self.m = self.factory(rec)
        self.m.fit(f, t, g)

    def predict_many(self, f):  # type: ignore[no-untyped-def]
        return np.asarray(self.m.predict_many(f), dtype=float)


class Fixed(Estimator):
    """Ablation: one fixed input set per axis (no automatic choice)."""

    def __init__(
        self, name: str, xs: tuple[str, ...], ys: tuple[str, ...], ridge: float = 0.3
    ) -> None:
        self.name, self.xs, self.ys, self.ridge = name, xs, ys, ridge

    def fit(self, f, t, g, rec):  # type: ignore[no-untyped-def]
        self.m = AxisModel(x_candidates=(self.xs,), y_candidates=(self.ys,), sweep_group=SWEEP)
        self.m.fit(f, t, g)

    def predict_many(self, f):  # type: ignore[no-untyped-def]
        return self.m.predict_many(f)


class Hybrid(Estimator):
    """D: the physical ray plus a calibrated ridge correction of its residuals."""

    name = "D hybrid (physical ray + ridge correction)"

    def fit(self, f, t, g, rec):  # type: ignore[no-untyped-def]
        self.p = PhysicalModel(px_per_cm=rec.px_per_cm)
        self.p.fit(f, t, g)
        residual = t - self.p.predict_many(f)
        base = base_matrix(f)
        w = _weights(g, SWEEP, 2.0)
        self.cx = AxisRidge(("ohR", "ohL", "yaw", "fx"), 3.0).fit(base, residual[:, 0], w)
        self.cy = AxisRidge(("op", "ov", "pitch", "fy"), 3.0).fit(base, residual[:, 1], w)

    def predict_many(self, f):  # type: ignore[no-untyped-def]
        base = base_matrix(f)
        return self.p.predict_many(f) + np.stack(
            [self.cx.predict(base), self.cy.predict(base)], axis=1
        )


class KernelRidge(Estimator):
    """C: Gaussian-kernel ridge (radial-basis mapping) on standardized inputs."""

    name = "C radial-basis kernel ridge"
    names = ("ohR", "ohL", "op", "ov", "yaw", "pitch", "fx", "fy")

    def fit(self, f, t, g, rec):  # type: ignore[no-untyped-def]
        from interactive_scrolling.gaze.axis_model import columns

        x = columns(base_matrix(f), self.names)
        self.mu, self.sd = x.mean(0), x.std(0) + 1e-6
        z = (x - self.mu) / self.sd
        self.z = z
        self.t_mean = t.mean(0)
        best = (math.inf, None)
        for gamma in (0.02, 0.05, 0.1, 0.3):
            for lam in (0.1, 1.0, 10.0):
                errs = []
                for k in np.unique(g):
                    if k == SWEEP:
                        continue
                    tr = g != k
                    a = self._alpha(z[tr], t[tr], gamma, lam)
                    p = self._k(z[~tr], z[tr], gamma) @ a + self.t_mean
                    errs.append(np.linalg.norm(p.mean(0) - t[~tr][0]))
                e = float(np.median(errs))
                if e < best[0]:
                    best = (e, (gamma, lam))
        self.gamma, self.lam = best[1]  # type: ignore[misc]
        self.alpha = self._alpha(z, t, self.gamma, self.lam)

    def _k(self, a, b, gamma):  # type: ignore[no-untyped-def]
        d = ((a[:, None, :] - b[None, :, :]) ** 2).sum(-1)
        return np.exp(-gamma * d)

    def _alpha(self, z, t, gamma, lam):  # type: ignore[no-untyped-def]
        k = self._k(z, z, gamma)
        return np.linalg.solve(k + lam * np.eye(len(z)), t - self.t_mean)

    def predict_many(self, f):  # type: ignore[no-untyped-def]
        from interactive_scrolling.gaze.axis_model import columns

        z = (columns(base_matrix(f), self.names) - self.mu) / self.sd
        return self._k(z, self.z, self.gamma) @ self.alpha + self.t_mean


def estimators() -> list[Estimator]:
    return [
        B11Physical(),
        Wrapped("A1 Brief 011 affine regression", lambda r: RidgeModel(position=False)),
        Wrapped("B0 affine + head position (B11)", lambda r: RidgeModel(position=True)),
        Wrapped("E region (nearest dot)", lambda r: RegionModel()),
        Hybrid(),
        KernelRidge(),
        Fixed("B1 per-axis: x per-eye offsets, y lid offset", ("ohR", "ohL"), ("ov",)),
        Fixed("B2 per-axis: y blink openness", ("ohR", "ohL"), ("op",)),
        Fixed("B3 per-axis: y openness + lid offset", ("ohR", "ohL"), ("op", "ov")),
        Fixed("B4 per-axis + head terms", ("ohR", "ohL", "yaw", "fx"), ("op", "ov", "pitch", "fy")),
        # Brief 013: the eye details (need protocol-2 recordings; skipped when absent).
        Fixed("B6 y: corner-relative iris + lid aperture", ("ohR", "ohL"), ("cv", "ap")),
        Fixed(
            "B7 y: eye details + openness + lid offset", ("ohR", "ohL"), ("cv", "ap", "op", "ov")
        ),
        Fixed("B8 + look-direction scores", ("ohR", "ohL", "lh"), ("cv", "ap", "lv", "op", "ov")),
        Fixed("B9 y: corner-relative iris only", ("ohR", "ohL"), ("cv",)),
        Fixed("B10 y: look-direction scores only", ("ohR", "ohL"), ("lv",)),
        Wrapped(
            "B5 per-axis, inputs chosen per user (Engine 2.0)",
            lambda r: AxisModel(sweep_group=SWEEP),
        ),
    ]


# ----------------------------------------------------------------------------- metrics


def short_rect(size: tuple[int, int]) -> tuple[float, float, float, float]:
    """A full-height 9:16 Short centred on the screen (the units of video-relative errors)."""
    w, h = size
    sw = h * 9 / 16
    return ((w - sw) / 2, 0.0, sw, float(h))


def predict_obs(est: Estimator, obs: list[Obs]) -> np.ndarray:
    out = np.full((len(obs), 2), np.nan)
    idx = [i for i, o in enumerate(obs) if o.valid]
    if idx:
        pred = est.predict_many([obs[i].features for i in idx])  # type: ignore[misc]
        out[idx] = pred
    return out


def point_metrics(pred: np.ndarray, truth: np.ndarray, size: tuple[int, int]) -> dict:
    ok = ~np.isnan(pred).any(axis=1)
    out: dict = {"n": len(truth), "estimated": int(ok.sum())}
    if not ok.any():
        return out
    p, t = pred[ok], truth[ok]
    w, h = size
    e = np.linalg.norm(p - t, axis=1)
    dx, dy = p[:, 0] - t[:, 0], p[:, 1] - t[:, 1]
    region = np.all(
        np.clip(p // [w / 3, h / 3], 0, 2) == np.clip(t // [w / 3, h / 3], 0, 2), axis=1
    )
    v3 = np.clip(p[:, 1] // (h / 3), 0, 2) == np.clip(t[:, 1] // (h / 3), 0, 2)
    h3 = np.clip(p[:, 0] // (w / 3), 0, 2) == np.clip(t[:, 0] // (w / 3), 0, 2)
    _, _, sw, sh = short_rect(size)
    out.update(
        median_px=round(float(np.median(e)), 1),
        mean_px=round(float(np.mean(e)), 1),
        p90_px=round(float(np.percentile(e, 90)), 1),
        x_median_abs_px=round(float(np.median(np.abs(dx))), 1),
        y_median_abs_px=round(float(np.median(np.abs(dy))), 1),
        x_bias_px=round(float(np.median(dx)), 1),
        y_bias_px=round(float(np.median(dy)), 1),
        region_3x3=round(float(region.mean()), 3),
        vertical_thirds=round(float(v3.mean()), 3),
        horizontal_thirds=round(float(h3.mean()), 3),
        short_relative_median=round(
            float(np.median(np.linalg.norm(np.stack([dx / sw, dy / sh], 1), axis=1))), 3
        ),
        short_x_median=round(float(np.median(np.abs(dx))) / sw, 3),
        short_y_median=round(float(np.median(np.abs(dy))) / sh, 3),
    )
    return out


def fixation_metrics(est: Estimator, obs: list[Obs], size: tuple[int, int]) -> dict:
    """Per dot: the mean estimate of its valid observations after the settle time."""
    rows = [o for o in obs if o.since >= SETTLE_S and o.target is not None]
    pred = predict_obs(est, rows)
    truth = np.array([o.target for o in rows], dtype=float).reshape(-1, 2)
    fp, ft = [], []
    for step in sorted({o.step for o in rows}):
        sel = np.array([o.step == step for o in rows]) & ~np.isnan(pred).any(axis=1)
        if sel.sum() >= 3:
            fp.append(pred[sel].mean(axis=0))
            ft.append(truth[sel][0])
        else:
            fp.append((math.nan, math.nan))
            ft.append(truth[np.array([o.step == step for o in rows])][0])
    fix = point_metrics(np.array(fp), np.array(ft), size)
    per = point_metrics(pred, truth, size)
    per["coverage"] = round(per["estimated"] / max(1, per["n"]), 3)
    return {"fixation": fix, "per_sample": per}


def head_segment(est: Estimator, obs: list[Obs]) -> dict:
    rows = [o for o in obs if o.target is not None]
    pred = predict_obs(est, rows)
    ok = ~np.isnan(pred).any(axis=1)
    if not ok.any():
        return {"n": len(rows), "coverage": 0.0}
    t = np.array([o.target for o in rows], dtype=float)[ok]
    e = np.linalg.norm(pred[ok] - t, axis=1)
    return {
        "n": len(rows),
        "coverage": round(float(ok.mean()), 3),
        "median_px": round(float(np.median(e)), 1),
        "spread_px": round(
            float(np.median(np.linalg.norm(pred[ok] - pred[ok].mean(0), axis=1))), 1
        ),
    }


def evaluate_estimator(est: Estimator, rec: Recording) -> dict:
    t0 = time.perf_counter()
    f, t, g = calibration_set(rec)
    est.fit(f, t, g, rec)
    fit_ms = (time.perf_counter() - t0) * 1000
    size = rec.size
    out: dict = {"fit_ms": round(fit_ms, 1), "calibration_samples": len(f)}
    out["evaluation"] = fixation_metrics(est, rec.seg("evaluation"), size)
    out["corners"] = fixation_metrics(est, rec.seg("corners"), size)
    for name in ("head_moves_eyes_fixed", "distance_far", "distance_near", "return"):
        out[name] = head_segment(est, rec.seg(name))
    look = rec.seg("look_away")
    pred = predict_obs(est, look)
    w, h = size
    on = (pred[:, 0] >= 0) & (pred[:, 0] < w) & (pred[:, 1] >= 0) & (pred[:, 1] < h)
    out["look_away"] = {
        "n": len(look),
        "estimated_share": round(float((~np.isnan(pred).any(axis=1)).mean()), 3),
        "on_screen_share": round(float(on.mean()), 3),
    }
    t1 = time.perf_counter()
    sample = [o.features for o in rec.obs if o.valid][:500]
    for fe in sample:
        est.predict_many([fe])  # type: ignore[list-item]
    out["predict_us"] = round((time.perf_counter() - t1) / max(1, len(sample)) * 1e6, 1)
    return out


# ----------------------------------------------------------------------------- temporal


def filters() -> dict[str, gf._Base]:
    return {
        "none": gf.NoFilter(),
        "B11 fixation (jump 350)": gf.default_filter(),
        "EMA 0.15 s": gf.EmaFilter(tau_s=0.15),
        "median 5": gf.MedianFilter(size=5),
        "One Euro (0.6, 0.01)": gf.OneEuroFilter(min_cutoff=0.6, beta=0.01),
        "One Euro (1.0, 0.02)": gf.OneEuroFilter(min_cutoff=1.0, beta=0.02),
        "Kalman": gf.KalmanFilter(),
        "fixation (jump 200)": gf.FixationFilter(jump_px=200.0),
        "fixation (jump 200, window 0.6 s)": gf.FixationFilter(jump_px=200.0, window_s=0.6),
        "confirmed One Euro (jump 150)": gf.ConfirmedOneEuroFilter(
            min_cutoff=0.6, beta=0.01, jump_px=150.0
        ),
        "confirmed One Euro (jump 350)": gf.ConfirmedOneEuroFilter(
            min_cutoff=0.6, beta=0.01, jump_px=350.0
        ),
        "Engine 2.0 (One Euro 0.6, 0.01 + blink hold-off in the engine)": gf.engine2_filter(),
    }


def run_filter(flt: gf._Base, est: Estimator, obs: list[Obs]) -> list[tuple[Obs, tuple | None]]:
    flt.reset()
    rows = obs[::LIVE_RATE_STEP]
    pred = predict_obs(est, rows)
    out = []
    for o, p in zip(rows, pred, strict=True):
        point = None if np.isnan(p).any() else (float(p[0]), float(p[1]))
        out.append((o, flt.update(o.t, point)))
    return out


def temporal(est: Estimator, rec: Recording) -> dict:
    out = {}
    trans = rec.seg("transitions")
    for name, flt in filters().items():
        # Transition latency: time after the dot moved until the filtered x passes the midpoint
        # between the two dots, and overshoot beyond the new dot (pixels).
        res = run_filter(flt, est, trans)
        lat, over = [], []
        for step in sorted({o.step for o in trans})[1:]:
            part = [(o, p) for o, p in res if o.step == step]
            if not part or part[0][0].target is None:
                continue
            tx = part[0][0].target[0]
            mid = rec.size[0] / 2
            sign = 1 if tx > mid else -1
            reached = next(
                (o.since for o, p in part if p is not None and sign * (p[0] - mid) > 0), None
            )
            if reached is not None:
                lat.append(reached)
            xs = [sign * (p[0] - tx) for _, p in part if p is not None]
            if xs:
                over.append(max(0.0, max(xs)))
        # Jitter: RMS distance of the filtered point from its own mean during a held dot.
        jit, err = [], []
        for seg_name in ("evaluation", "corners"):
            obs = rec.seg(seg_name)
            res2 = run_filter(flt, est, obs)
            for step in sorted({o.step for o in obs}):
                pts = np.array(
                    [p for o, p in res2 if o.step == step and o.since >= 0.8 and p is not None]
                )
                if len(pts) >= 5:
                    jit.append(float(np.sqrt(np.mean(np.sum((pts - pts.mean(0)) ** 2, 1)))))
                    target = next(o.target for o in obs if o.step == step)
                    err.append(float(np.median(np.linalg.norm(pts - np.array(target), axis=1))))
        # Blinks: how far the filtered point moves while blinking at the centre dot.
        res3 = run_filter(flt, est, rec.seg("blinks"))
        pts = np.array([p for _, p in res3 if p is not None])
        blink = (
            float(np.percentile(np.linalg.norm(pts - np.median(pts, 0), axis=1), 95))
            if len(pts) > 3
            else None
        )
        out[name] = {
            "transition_latency_s": round(float(np.median(lat)), 3) if lat else None,
            "transitions_reached": f"{len(lat)}/{len(sorted({o.step for o in trans})[1:])}",
            "overshoot_px": round(float(np.median(over)), 1) if over else None,
            "jitter_rms_px": round(float(np.median(jit)), 1) if jit else None,
            "held_dot_error_px": round(float(np.median(err)), 1) if err else None,
            "blink_p95_move_px": round(blink, 1) if blink is not None else None,
        }
    return out


def engine_replay(model, rec: Recording, legacy: bool = False) -> dict:  # type: ignore[no-untyped-def]
    """The live ``GazeEngine`` (blink hold-off, calibrated-range check, filter) replayed on the
    recorded features at the live face rate. Per segment: share of observations with a shown
    point, error and jitter of the shown point, and blink / look-away / return behaviour."""
    from interactive_scrolling.gaze import calibration_store as store
    from interactive_scrolling.gaze.engine import GazeEngine, State

    w, h = rec.size
    screen = store.ScreenInfo("rec", 0, 0, w, h, 1.0, 0.0, 0.0)
    calibration = store.Calibration(model, screen, store.CameraInfo(0, 0, 0), "replay")
    out: dict = {}
    for name in (
        "evaluation",
        "corners",
        "transitions",
        "head_moves_eyes_fixed",
        "blinks",
        "look_away",
        "return",
        "distance_far",
        "distance_near",
    ):
        engine = GazeEngine(calibration=calibration, enabled=True)
        if legacy:  # the Brief 011 engine: fixation filter, no blink hold-off
            engine.filter = gf.default_filter()  # type: ignore[assignment]
            engine.blink_hold_s = 0.0
        rows = rec.seg(name)[::LIVE_RATE_STEP]
        shown, errs, reasons = 0, [], {}
        per_step: dict[int, list] = {}
        first_back = None
        for o in rows:
            sample = engine.update_features(o.t, o.features)
            if sample.state == State.TRACKING and sample.point is not None:
                shown += 1
                if o.target is not None and o.since >= SETTLE_S:
                    errs.append(math.dist(sample.point, o.target))
                    per_step.setdefault(o.step, []).append(sample.point)
                if (
                    name == "return"
                    and first_back is None
                    and o.target is not None
                    and math.dist(sample.point, o.target) <= 200
                ):
                    first_back = o.since
            else:
                reasons[sample.reason or sample.state] = (
                    reasons.get(sample.reason or sample.state, 0) + 1
                )
        jitter = [
            float(np.sqrt(np.mean(np.sum((np.array(v) - np.mean(v, 0)) ** 2, 1))))
            for v in per_step.values()
            if len(v) >= 5
        ]
        seg_out = {
            "observations": len(rows),
            "shown_share": round(shown / max(1, len(rows)), 3),
            "hidden_reasons": reasons,
        }
        if errs:
            seg_out["shown_median_error_px"] = round(float(np.median(errs)), 1)
        if jitter:
            seg_out["jitter_rms_px"] = round(float(np.median(jitter)), 1)
        if name == "return":
            seg_out["seconds_until_within_200_px"] = first_back
        out[name] = seg_out
    return out


# ----------------------------------------------------------------------------- calibration


POOL_SEGMENTS = ("calibration", "evaluation", "corners")


def pooled_targets(rec: Recording) -> dict[tuple[float, float], list[Obs]]:
    """Every held dot of the recording (calibration, evaluation, corners), by target."""
    pool: dict[tuple[float, float], list[Obs]] = {}
    for o in rec.seg(*POOL_SEGMENTS, settle=SETTLE_S):
        if o.valid and o.target is not None:
            pool.setdefault(o.target, []).append(o)
    return pool


def strategy_points(name: str, w: int, h: int) -> list[tuple[float, float]]:
    nine = [(u * w, v * h) for u, v in cal.CALIBRATION_POINTS]
    if name == "5 dots":
        return [(u * w, v * h) for u, v in cal.FIVE_POINTS]
    if name == "9 dots":
        return nine
    if name == "13 dots (9 + inner diagonals)":
        return nine + [(u * w, v * h) for u, v in ((0.3, 0.3), (0.7, 0.3), (0.3, 0.7), (0.7, 0.7))]
    if name == "13 dots (9 + edge midpoints)":
        return nine + [(u * w, v * h) for u, v in ((0.5, 0.2), (0.5, 0.8), (0.2, 0.5), (0.8, 0.5))]
    if name == "17 dots":
        return (
            nine
            + [(u * w, v * h) for u, v in ((0.3, 0.3), (0.7, 0.3), (0.3, 0.7), (0.7, 0.7))]
            + [(u * w, v * h) for u, v in ((0.5, 0.2), (0.5, 0.8), (0.2, 0.5), (0.8, 0.5))]
        )
    raise KeyError(name)


STRATEGIES = (
    "5 dots",
    "9 dots",
    "13 dots (9 + inner diagonals)",
    "13 dots (9 + edge midpoints)",
    "17 dots",
)


def calibration_strategies(rec: Recording, factory) -> dict:  # type: ignore[no-untyped-def]
    """Fit on a subset of the recorded dots, score on the dots no strategy uses (the four
    near-corner evaluation dots and the four corners), so every strategy has the same test
    set. Proxy only: the extra dots were recorded after the calibration pass."""
    w, h = rec.size
    pool = pooled_targets(rec)

    def near(p: tuple[float, float]) -> tuple[float, float] | None:
        best = min(pool, key=lambda q: math.dist(q, p), default=None)
        return best if best is not None and math.dist(best, p) < 5 else None

    used_any = {near(p) for s in STRATEGIES for p in strategy_points(s, w, h)}
    test = [p for p in pool if p not in used_any]
    out = {}
    for s in STRATEGIES:
        pts = [q for p in strategy_points(s, w, h) if (q := near(p)) is not None]
        feats, targets, groups = [], [], []
        for gi, q in enumerate(pts):
            for o in pool[q]:
                feats.append(o.features)
                targets.append(q)
                groups.append(gi)
        for o in rec.seg("calibration_sweep", settle=SETTLE_S):
            if o.valid and o.target is not None:
                feats.append(o.features)
                targets.append(o.target)
                groups.append(SWEEP)
        model = factory()
        if isinstance(model, AxisModel):
            model.sweep_group = SWEEP
        model.fit(feats, np.array(targets, dtype=float), np.array(groups))
        errs, v3 = [], []
        for q in test:
            p = np.nanmean(unchecked(model, [o.features for o in pool[q]]), axis=0)
            errs.append(math.dist(p, q))
            v3.append(min(2, int(p[1] // (h / 3))) == min(2, int(q[1] // (h / 3))))
        out[s] = {
            "dots_used": len(pts),
            "test_dots": len(test),
            "fixation_median_px": round(float(np.median(errs)), 1),
            "vertical_thirds": round(float(np.mean(v3)), 3),
        }
    return out


def unchecked(model, feats):  # type: ignore[no-untyped-def]
    """Model output without the calibrated-range check (to compare mappings alone)."""
    if isinstance(model, AxisModel):
        return model.predict_many(feats, checked=False)
    return model.predict_many(feats)


def cross_session(recs: list[Recording], factory) -> list[dict]:  # type: ignore[no-untyped-def]
    """A calibration from one session used on the evaluation pass of another."""
    out = []
    for a in recs:
        f, t, g = calibration_set(a)
        model = factory()
        model.fit(f, t, g)

        class _E(Estimator):
            def __init__(self, m) -> None:  # type: ignore[no-untyped-def]
                self.m = m

            def predict_many(self, ff):  # type: ignore[no-untyped-def]
                return unchecked(self.m, ff)

        for b in recs:
            if a is b or a.size != b.size:
                continue
            fx = fixation_metrics(_E(model), b.seg("evaluation"), b.size)["fixation"]
            out.append(
                {
                    "calibrated_on": a.session,
                    "evaluated_on": b.session,
                    "fixation_median_px": fx.get("median_px"),
                    "vertical_thirds": fx.get("vertical_thirds"),
                }
            )
    return out


def gate_sweep(rec: Recording, factory) -> list[dict]:  # type: ignore[no-untyped-def]
    """Coverage against accuracy for different minimum openness (blink) thresholds."""
    from dataclasses import replace

    out = []
    f, t, g = calibration_set(rec)
    model = factory()
    model.fit(f, t, g)
    rows = [o for o in rec.seg("evaluation", "corners", settle=SETTLE_S) if o.features is not None]
    for thr in (0.3, 0.45, 0.6, 0.75, 0.85):
        keep = []
        for o in rows:
            fe = o.features
            assert fe is not None
            gated_other = (not fe.valid) and fe.reason != "eyes closed or blinking"
            ok = min(fe.right.openness, fe.left.openness) >= thr and not gated_other
            keep.append(ok)
        sel = [o for o, k in zip(rows, keep, strict=True) if k]
        if not sel:
            continue
        p = unchecked(model, [replace(o.features, valid=True) for o in sel])  # type: ignore[type-var]
        e = np.linalg.norm(p - np.array([o.target for o in sel]), axis=1)
        out.append(
            {
                "min_openness": thr,
                "coverage": round(len(sel) / len(rows), 3),
                "per_sample_median_px": round(float(np.median(e)), 1),
            }
        )
    return out


# ----------------------------------------------------------------------------- main


def inventory(rec: Recording) -> dict:
    t = np.array([o.t for o in rec.obs])
    reasons: dict[str, int] = {}
    for o in rec.obs:
        r = "no face" if o.features is None else o.features.reason
        reasons[r] = reasons.get(r, 0) + 1
    has_detail = any(o.features is not None and o.features.right_detail for o in rec.obs)
    return {
        "session": rec.session,
        "note": rec.note,
        "screen": rec.screen,
        "observations": len(rec.obs),
        "duration_s": round(float(t[-1] - t[0]), 1),
        "rate_hz": round(1 / float(np.median(np.diff(t))), 1),
        "camera_aspect": rec.obs[0].features.image_aspect if rec.obs[0].features else None,
        "labelled_targets": sum(1 for o in rec.obs if o.target is not None),
        "segments": sorted({o.segment for o in rec.obs}),
        "reasons": reasons,
        "eye_details": has_detail,
    }


def report(recs: list[Recording], label: str) -> dict:
    out: dict = {"split": label, "recordings": [inventory(r) for r in recs], "estimators": {}}
    for r in recs:
        for est in estimators():
            out["estimators"].setdefault(est.name, {})[r.session] = evaluate_estimator(est, r)
    best = Wrapped("B5", lambda r: AxisModel(sweep_group=SWEEP))
    base11 = B11Physical()
    out["temporal"] = {}
    for r in recs:
        best.fit(*calibration_set(r), r)
        base11.fit(*calibration_set(r), r)
        out["temporal"][r.session] = {"Engine 2.0": temporal(best, r), "B11": temporal(base11, r)}
    out["engine_replay"] = {}
    for r in recs:
        m = AxisModel(sweep_group=SWEEP)
        m.fit(*calibration_set(r))
        out["engine_replay"][r.session] = engine_replay(m, r)
        b = B11Physical()
        b.fit(*calibration_set(r), r)
        out["engine_replay"][r.session + " (Brief 011 engine)"] = engine_replay(b.m, r, True)
    out["calibration_strategies"] = {
        r.session: calibration_strategies(r, lambda: AxisModel(sweep_group=SWEEP)) for r in recs
    }
    out["cross_session"] = cross_session(recs, lambda: AxisModel(sweep_group=SWEEP))
    out["cross_session_b11"] = cross_session(
        recs, lambda: PhysicalModel(px_per_cm=recs[0].px_per_cm)
    )
    out["gate"] = {r.session: gate_sweep(r, lambda: AxisModel(sweep_group=SWEEP)) for r in recs}
    out["selected_inputs"] = {}
    for r in recs:
        m = AxisModel(sweep_group=SWEEP)
        m.fit(*calibration_set(r))
        out["selected_inputs"][r.session] = {
            **m.inputs,
            "ridge": [m.x.ridge, m.y.ridge],  # type: ignore[union-attr]
            "cv_px": [round(v, 1) for v in m.cv_px],
        }
    return out


def summary_table(rep: dict) -> str:
    lines = [f"== {rep['split']}"]
    sessions = [r["session"] for r in rep["recordings"]]
    lines.append(
        f"{'estimator':52s} " + " | ".join(f"{s[-6:]}: fix  x   y  v3  r9  short" for s in sessions)
    )
    for name, per in rep["estimators"].items():
        cells = []
        for s in sessions:
            fx = per[s]["evaluation"]["fixation"]
            cells.append(
                f"{fx.get('median_px', 0):5.0f} {fx.get('x_median_abs_px', 0):4.0f} "
                f"{fx.get('y_median_abs_px', 0):4.0f} {fx.get('vertical_thirds', 0):.2f} "
                f"{fx.get('region_3x3', 0):.2f} {fx.get('short_relative_median', 0):.2f}"
            )
        lines.append(f"{name:52s} " + " | ".join(cells))
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dev", nargs="+", type=Path, required=True)
    parser.add_argument("--final", nargs="*", type=Path, default=[])
    parser.add_argument("--out", type=Path, default=Path("reports/b12/research"))
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    reports = [report([load(p) for p in args.dev], "development")]
    if args.final:
        reports.append(report([load(p) for p in args.final], "final (untouched)"))
    text = "\n\n".join(summary_table(r) for r in reports)
    print(text)
    args.out.with_suffix(".json").write_text(json.dumps(reports, indent=1), encoding="utf-8")
    args.out.with_suffix(".txt").write_text(text + "\n", encoding="utf-8")
    print(f"\nwritten {args.out.with_suffix('.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
