"""Gaze calibration: targets, sample cleaning, model choice and accuracy metrics (Brief 011).

Calibration samples fit the model; *evaluation* samples (different screen points, collected
in a separate pass) only score it. The model family (affine / quadratic, with or without head
position) is chosen by leave-one-target-out cross-validation on the calibration samples, never
on evaluation samples, so the reported evaluation error is not a training error.

Stored after calibration: the model coefficients, the screen geometry and the camera it was
made with (to say when it no longer applies), and summary numbers. Never the samples.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from interactive_scrolling.gaze.features import GazeFeatures
from interactive_scrolling.gaze.models import RidgeModel

CALIBRATION_POINTS: tuple[tuple[float, float], ...] = tuple(
    (x, y) for y in (0.1, 0.5, 0.9) for x in (0.1, 0.5, 0.9)
)
FIVE_POINTS = ((0.1, 0.1), (0.9, 0.1), (0.5, 0.5), (0.1, 0.9), (0.9, 0.9))
EVALUATION_POINTS: tuple[tuple[float, float], ...] = (
    (0.3, 0.3),
    (0.7, 0.3),
    (0.3, 0.7),
    (0.7, 0.7),
    (0.5, 0.2),
    (0.5, 0.8),
    (0.2, 0.5),
    (0.8, 0.5),
    (0.15, 0.15),
    (0.85, 0.15),
    (0.15, 0.85),
    (0.85, 0.85),
)
"""Intermediate, edge-near and corner-near points, none of them a Brief 011 calibration point."""

EDGE_MIDPOINTS: tuple[tuple[float, float], ...] = ((0.5, 0.2), (0.5, 0.8), (0.2, 0.5), (0.8, 0.5))
CALIBRATION_POINTS_2: tuple[tuple[float, float], ...] = CALIBRATION_POINTS + EDGE_MIDPOINTS
"""Calibration 2.0 (Brief 012): the 9-dot grid plus four edge midpoints, shown in a shuffled
order after a lead-in. Reasons (CALIBRATION_BENCHMARK_012.md): with 9 dots one bad dot changed
the fitted model a lot on the Director's recordings (leaving out the first dot moved the
horizontal evaluation error from 56 to 105 px), five vertical levels support the weak vertical
axis, and the shuffled order keeps a slow posture change from looking like a gaze change.
Re-using the recorded dots as a stand-in for a 13-dot calibration was inconclusive (better in
one development session, worse in the other), so the benefit still has to be confirmed on
recordings made with this protocol."""
ACCURACY_POINTS: tuple[tuple[float, float], ...] = tuple(
    p for p in EVALUATION_POINTS if p not in EDGE_MIDPOINTS
)
"""Accuracy-check screen points (Brief 012): the Brief 011 evaluation points that are not
Calibration 2.0 dots."""
LEAD_IN_S = 2.0
"""Calibration 2.0 starts with the instruction alone, before the first dot. In the Director's
recordings the user was still reading the instruction line at the top of the screen during the
first dot, so its samples pointed at the text instead of the dot."""


def video_grid(
    rect: tuple[float, float, float, float],
    avoid: tuple[tuple[float, float], ...] = (),
    min_distance: float = 50.0,
) -> tuple[tuple[float, float], ...]:
    """Evaluation points inside the video rectangle (x, y, w, h in screen pixels), one per
    cell of a 3 x 3 grid - the regions the video-region accuracy refers to. A point that would
    lie within ``min_distance`` of a calibration point (``avoid``) moves within its own cell
    (a sixth of the cell to the side), so evaluation never repeats a calibration target."""
    x, y, w, h = rect
    points = []
    for j in range(3):
        for i in range(3):
            px, py = x + (i + 0.5) * w / 3, y + (j + 0.5) * h / 3
            if any(math.dist((px, py), a) < min_distance for a in avoid):
                px += w / 18
                py += h / 18
            points.append((px, py))
    return tuple(points)


SETTLE_S = 0.6
HOLD_S = 1.6
MAD_LIMIT = 3.5
MIN_SAMPLES_PER_TARGET = 4
MIN_TARGETS = 7
"""Calibration needs clean samples at 7 of the 9 targets (a target with fewer than 4 clean
samples is left out)."""
MIN_TARGET_SHARE = 0.75
"""Calibration 2.0: clean samples at three quarters of the dots (10 of 13)."""


def min_targets(dots: int) -> int:
    return MIN_TARGETS if dots <= 9 else math.ceil(MIN_TARGET_SHARE * dots)


@dataclass(frozen=True)
class Sample:
    target: int
    """Index into the target list of its pass."""
    point_px: tuple[float, float]
    features: GazeFeatures | None
    """None: no face; ``features.valid`` False: rejected by the quality gate."""


def clean(samples: Sequence[Sample]) -> tuple[list[Sample], dict]:
    """Valid samples without outliers (per target: iris offsets further than ``MAD_LIMIT``
    median absolute deviations from the target's median - saccades away from the dot,
    landmark glitches). Returns the kept samples and counts."""
    counts = {"total": len(samples), "no_face": 0, "gated": 0, "outliers": 0}
    by_target: dict[int, list[Sample]] = {}
    for s in samples:
        if s.features is None:
            counts["no_face"] += 1
        elif not s.features.valid:
            counts["gated"] += 1
        else:
            by_target.setdefault(s.target, []).append(s)
    kept: list[Sample] = []
    for items in by_target.values():
        x = np.array([s.features.vector("both", False)[:2] for s in items if s.features])
        median = np.median(x, axis=0)
        mad = np.median(np.abs(x - median), axis=0) * 1.4826 + 1e-4
        for s, row in zip(items, x, strict=True):
            if np.all(np.abs(row - median) <= MAD_LIMIT * mad):
                kept.append(s)
            else:
                counts["outliers"] += 1
    counts["kept"] = len(kept)
    return kept, counts


def arrays(samples: Sequence[Sample]) -> tuple[list[GazeFeatures], np.ndarray, np.ndarray]:
    features = [s.features for s in samples if s.features is not None]
    targets = np.array([s.point_px for s in samples if s.features is not None], dtype=float)
    groups = np.array([s.target for s in samples if s.features is not None])
    return features, targets, groups


CANDIDATES = (
    {"position": True, "quadratic": False},
    {"position": False, "quadratic": False},
    {"position": True, "quadratic": True},
)


def fit(samples: Sequence[Sample], family: dict | None = None) -> tuple[RidgeModel, dict]:
    """Fit the gaze model on calibration samples. Without ``family`` the candidate with the
    smallest leave-one-target-out error is chosen (calibration data only)."""
    counts: dict[int, int] = {}
    for s in samples:
        if s.features is not None:
            counts[s.target] = counts.get(s.target, 0) + 1
    usable = {t for t, n in counts.items() if n >= MIN_SAMPLES_PER_TARGET}
    if len([t for t in usable if t < len(CALIBRATION_POINTS)]) < MIN_TARGETS:
        raise ValueError(
            f"clean samples at only {len(usable)} of the targets (at least {MIN_TARGETS} needed)"
        )
    features, targets, groups = arrays([s for s in samples if s.target in usable])
    targets_present = len(usable)
    families = [family] if family is not None else list(CANDIDATES)
    best: tuple[float, dict] | None = None
    for candidate in families:
        err = loto_error(features, targets, groups, candidate)
        if best is None or err < best[0]:
            best = (err, candidate)
    assert best is not None
    model = RidgeModel(**best[1])
    model.fit(features, targets, groups)
    residual = np.linalg.norm(model.predict_many(features) - targets, axis=1)
    return model, {
        "family": model.name,
        "cv_median_px": round(best[0], 1),
        "fit_median_px": round(float(np.median(residual)), 1),
        "targets": targets_present,
        "samples": len(features),
    }


def loto_error(
    features: list[GazeFeatures], targets: np.ndarray, groups: np.ndarray, family: dict
) -> float:
    errors = []
    for g in np.unique(groups):
        train = groups != g
        model = RidgeModel(**family)
        model.fit(
            [f for f, t in zip(features, train, strict=True) if t], targets[train], groups[train]
        )
        test = [f for f, t in zip(features, ~train, strict=True) if t]
        errors.append(np.linalg.norm(model.predict_many(test) - targets[~train], axis=1))
    return float(np.median(np.concatenate(errors)))


def metrics(
    predicted: np.ndarray,
    truth: np.ndarray,
    screen: tuple[int, int],
    video_rect: tuple[float, float, float, float] | None = None,
) -> dict:
    """Accuracy of predictions against true screen points (pixels). ``video_rect`` (x, y, w, h)
    adds the video-relative error and inside/outside-video classification."""
    predicted = np.asarray(predicted, dtype=float).reshape(-1, 2)
    truth = np.asarray(truth, dtype=float).reshape(-1, 2)
    ok = ~np.isnan(predicted).any(axis=1)
    p, t = predicted[ok], truth[ok]
    unknown = round(1 - float(ok.mean()), 3) if len(ok) else 0.0
    out: dict = {"samples": len(truth), "unknown_share": unknown}
    if not len(p):
        return out
    err = np.linalg.norm(p - t, axis=1)
    w, h = screen
    diagonal = math.hypot(w, h)
    cell = np.array([w / 3, h / 3])
    region = np.all(np.clip(p // cell, 0, 2) == np.clip(t // cell, 0, 2), axis=1)
    rows = np.clip(p[:, 1] // cell[1], 0, 2) == np.clip(t[:, 1] // cell[1], 0, 2)
    dx, dy = p[:, 0] - t[:, 0], p[:, 1] - t[:, 1]
    out.update(
        {
            "x_median_abs_px": round(float(np.median(np.abs(dx))), 1),
            "y_median_abs_px": round(float(np.median(np.abs(dy))), 1),
            "x_bias_px": round(float(np.median(dx)), 1),
            "y_bias_px": round(float(np.median(dy)), 1),
            "vertical_thirds_accuracy": round(float(rows.mean()), 3),
            "median_px": round(float(np.median(err)), 1),
            "mean_px": round(float(np.mean(err)), 1),
            "p90_px": round(float(np.percentile(err, 90)), 1),
            "p95_px": round(float(np.percentile(err, 95)), 1),
            "median_share_of_diagonal": round(float(np.median(err)) / diagonal, 4),
            "region_3x3_accuracy": round(float(region.mean()), 3),
        }
    )
    if video_rect is not None:
        vx, vy, vw, vh = video_rect

        def inside(q: np.ndarray) -> np.ndarray:
            return (q[:, 0] >= vx) & (q[:, 0] <= vx + vw) & (q[:, 1] >= vy) & (q[:, 1] <= vy + vh)

        truth_in = inside(t)
        out["inside_video_accuracy"] = round(float((inside(p) == truth_in).mean()), 3)
        if truth_in.any():
            norm = np.array([vw, vh])
            u_err = np.linalg.norm((p[truth_in] - t[truth_in]) / norm, axis=1)
            out["video_relative_median"] = round(float(np.median(u_err)), 3)
            vcell = norm / 3
            origin = np.array([vx, vy])
            pv = np.clip((p[truth_in] - origin) // vcell, 0, 2)
            tv = np.clip((t[truth_in] - origin) // vcell, 0, 2)
            out["video_region_3x3_accuracy"] = round(float(np.all(pv == tv, axis=1).mean()), 3)
            out["video_vertical_thirds_accuracy"] = round(float((pv[:, 1] == tv[:, 1]).mean()), 3)
            out["video_samples"] = int(truth_in.sum())
    return out


def quality_label(evaluation_median_share: float | None, cv_median_share: float) -> str:
    """A plain-language calibration result (thresholds as share of the screen diagonal)."""
    share = evaluation_median_share if evaluation_median_share is not None else cv_median_share
    if share <= 0.06:
        return "good"
    if share <= 0.12:
        return "usable for broad regions"
    return "poor - recalibrate"


# ----------------------------------------------------------------- Calibration 2.0 feedback


class Feedback:
    """Plain-language calibration results (Brief 012, CP 80.3)."""

    GOOD = "Good calibration"
    LIMITED = "Limited calibration: broad regions only"
    RECALIBRATE = "Recalibration recommended"
    INSUFFICIENT = "Insufficient usable samples"
    HEAD_MOVED = "Excessive head movement"
    LIGHTING = "Lighting problem"
    PLACEMENT = "Camera placement problem"


ADVICE = {
    Feedback.INSUFFICIENT: "Too few camera frames showed both eyes open; make sure your face is "
    "fully visible and evenly lit, then calibrate again.",
    Feedback.HEAD_MOVED: "Your head moved between the dots. Sit comfortably, keep your head "
    "still and follow the dots with your eyes only.",
    Feedback.LIGHTING: "Many frames were rejected or the eye positions were unsteady, which "
    "usually means too little or uneven light on your face.",
    Feedback.PLACEMENT: "The camera sees your face from a steep angle or from far away; place it "
    "centred at the top of the screen, about an arm's length from you.",
}
HEAD_SCALE_RANGE = 0.15
"""Relative change of the face scale between calibration dots (leaning in or back)."""
HEAD_POSITION_RANGE = 0.06
"""Change of the face position between dots (share of the camera image)."""
HEAD_ANGLE_RANGE = 12.0
"""Change of head yaw or pitch between dots (degrees)."""
UNUSABLE_SHARE = 0.3
NOISY_OFFSET = 0.02
"""Median within-dot standard deviation of the iris offset (eye widths) above which the eye
positions are called unsteady (Director's recordings: 0.002-0.02 in normal light)."""
PLACEMENT_ANGLE = 22.0
PLACEMENT_MIN_SCALE = 0.055


def assess(samples: Sequence[Sample], cv_share: float | None) -> tuple[str, list[str]]:
    """The main calibration result and any specific problems found, from the calibration
    samples themselves (dots only, without the head sweep) and the cross-validated error as a
    share of the screen diagonal. Every problem is a measured threshold above, never a guess."""
    problems: list[str] = []
    total = len(samples)
    usable = [s for s in samples if s.features is not None and s.features.valid]
    if total and 1 - len(usable) / total > UNUSABLE_SHARE:
        problems.append(Feedback.LIGHTING)
    by_dot: dict[int, list[GazeFeatures]] = {}
    for s in usable:
        assert s.features is not None
        by_dot.setdefault(s.target, []).append(s.features)
    if len(by_dot) >= 3:
        med = np.array(
            [
                np.median(
                    [[f.face_scale, f.face_x, f.face_y, f.yaw, f.pitch] for f in feats], axis=0
                )
                for feats in by_dot.values()
            ]
        )
        scale_range = float(np.ptp(med[:, 0])) / max(1e-6, float(np.median(med[:, 0])))
        position_range = max(float(np.ptp(med[:, 1])), float(np.ptp(med[:, 2])))
        angle_range = max(float(np.ptp(med[:, 3])), float(np.ptp(med[:, 4])))
        if (
            scale_range > HEAD_SCALE_RANGE
            or position_range > HEAD_POSITION_RANGE
            or angle_range > HEAD_ANGLE_RANGE
        ):
            problems.append(Feedback.HEAD_MOVED)
        spreads = [
            float(np.std([(f.right.offset_h + f.left.offset_h) / 2 for f in feats]))
            for feats in by_dot.values()
            if len(feats) >= 3
        ]
        noise = float(np.median(spreads)) if spreads else 0.0
        if noise > NOISY_OFFSET and Feedback.LIGHTING not in problems:
            problems.append(Feedback.LIGHTING)
        typical = np.median(med, axis=0)
        if (
            abs(typical[3]) > PLACEMENT_ANGLE
            or abs(typical[4]) > PLACEMENT_ANGLE
            or typical[0] < PLACEMENT_MIN_SCALE
        ):
            problems.append(Feedback.PLACEMENT)
    if cv_share is None:
        return Feedback.INSUFFICIENT, problems
    if cv_share <= 0.06 and not problems:
        return Feedback.GOOD, problems
    if cv_share <= 0.12:
        return Feedback.LIMITED, problems
    return Feedback.RECALIBRATE, problems
