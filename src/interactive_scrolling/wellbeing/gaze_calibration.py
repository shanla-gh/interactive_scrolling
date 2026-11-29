"""Gaze calibration and accuracy measurement (Brief 009 tool, shared with the app in Brief 010).

A person looks at a sequence of screen targets: 9 *calibration* points, then 8 *different*
*evaluation* points, then the centre again (drift). Models are fitted on calibration samples
only and scored on evaluation samples only, so the numbers are not training accuracy.

Features per sample (from ``wellbeing/gaze.py``): the mean iris offset of both eyes
(horizontal, vertical, in eye widths) and head yaw / pitch / roll. Models:

* ``affine_9``: screen x, y = linear function of the features, fitted on all 9 points;
* ``affine_5``: the same fitted on 5 points only (corners and centre), the shorter procedure;
* ``quadratic_9``: adds squared iris terms.

Reported per model: median / p90 pixel error, error as a share of the screen diagonal, 3 x 3
region accuracy; overall: tracking availability (usable samples / all samples), sample counts
and duration. Only these aggregates are kept - never images, landmarks or gaze coordinates.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

CALIBRATION: list[tuple[float, float]] = [(x, y) for y in (0.1, 0.5, 0.9) for x in (0.1, 0.5, 0.9)]
FIVE_POINT = {(0.1, 0.1), (0.9, 0.1), (0.5, 0.5), (0.1, 0.9), (0.9, 0.9)}
EVALUATION: list[tuple[float, float]] = [
    (0.3, 0.3),
    (0.7, 0.3),
    (0.3, 0.7),
    (0.7, 0.7),
    (0.5, 0.2),
    (0.5, 0.8),
    (0.2, 0.5),
    (0.8, 0.5),
]
DRIFT: list[tuple[float, float]] = [(0.5, 0.5)]
SETTLE_S = 0.6
"""Samples of the first 0.6 s at each target are skipped: the eyes are still moving."""
MIN_CALIBRATION_SAMPLES = 20
MIN_EVALUATION_SAMPLES = 10


@dataclass(frozen=True, slots=True)
class Target:
    x: float
    y: float
    phase: str
    """``calibration``, ``evaluation`` or ``drift check``."""


def targets() -> list[Target]:
    return (
        [Target(x, y, "calibration") for x, y in CALIBRATION]
        + [Target(x, y, "evaluation") for x, y in EVALUATION]
        + [Target(x, y, "drift check") for x, y in DRIFT]
    )


def features(estimate) -> list[float]:  # type: ignore[no-untyped-def]
    r, left = estimate.right, estimate.left
    return [
        (r.offset_h + left.offset_h) / 2,
        (r.offset_v + left.offset_v) / 2,
        estimate.head_yaw_deg / 30,
        estimate.head_pitch_deg / 30,
        estimate.head_roll_deg / 30,
    ]


def design(x: np.ndarray, quadratic: bool) -> np.ndarray:
    columns = [np.ones(len(x)), *x.T]
    if quadratic:
        columns += [x[:, 0] ** 2, x[:, 1] ** 2, x[:, 0] * x[:, 1]]
    return np.stack(columns, axis=1)


def fit(x: np.ndarray, y: np.ndarray, quadratic: bool, ridge: float = 1e-3) -> np.ndarray:
    a = design(x, quadratic)
    return np.linalg.solve(a.T @ a + ridge * np.eye(a.shape[1]), a.T @ y)


def _score(
    coef: np.ndarray,
    quadratic: bool,
    data: list[tuple[list[float], Target]],
    width: int,
    height: int,
) -> dict:
    x = np.array([f for f, _ in data])
    truth = np.array([[t.x * width, t.y * height] for _, t in data])
    predicted = design(x, quadratic) @ coef
    errors = np.linalg.norm(predicted - truth, axis=1)
    cell_w, cell_h = width / 3, height / 3
    region_ok = np.mean(
        (np.clip(predicted[:, 0] // cell_w, 0, 2) == truth[:, 0] // cell_w)
        & (np.clip(predicted[:, 1] // cell_h, 0, 2) == truth[:, 1] // cell_h)
    )
    diagonal = float(np.hypot(width, height))
    return {
        "median_px": round(float(np.median(errors))),
        "p90_px": round(float(np.percentile(errors, 90))),
        "median_share_of_diagonal": round(float(np.median(errors)) / diagonal, 3),
        "region_3x3_accuracy": round(float(region_ok), 3),
        "samples": len(data),
    }


def evaluate(
    samples: list[tuple[int, list[float] | None]],
    points: list[Target],
    width: int,
    height: int,
) -> dict:
    """Fit on calibration samples, score on evaluation (and drift) samples.

    ``samples`` are (target index, features or ``None`` when no usable estimate existed).
    """
    usable = [(i, f) for i, f in samples if f is not None]
    report: dict = {
        "screen_px": [width, height],
        "samples": len(samples),
        "tracking_availability": round(len(usable) / max(1, len(samples)), 3),
    }
    calibration = [(f, points[i]) for i, f in usable if points[i].phase == "calibration"]
    evaluation = [(f, points[i]) for i, f in usable if points[i].phase == "evaluation"]
    drift = [(f, points[i]) for i, f in usable if points[i].phase == "drift check"]
    report["calibration_samples"] = len(calibration)
    report["evaluation_samples"] = len(evaluation)
    if len(calibration) < MIN_CALIBRATION_SAMPLES or len(evaluation) < MIN_EVALUATION_SAMPLES:
        report["result"] = "not enough usable samples"
        return report
    five = [(f, t) for f, t in calibration if (t.x, t.y) in FIVE_POINT]
    for name, subset, quadratic in (
        ("affine_9", calibration, False),
        ("affine_5", five, False),
        ("quadratic_9", calibration, True),
    ):
        if len(subset) < MIN_CALIBRATION_SAMPLES // 2:
            continue
        x = np.array([f for f, _ in subset])
        y = np.array([[t.x * width, t.y * height] for _, t in subset])
        coef = fit(x, y, quadratic)
        result = {"evaluation": _score(coef, quadratic, evaluation, width, height)}
        if drift:
            result["drift_centre"] = _score(coef, quadratic, drift, width, height)
        report[name] = result
    report["result"] = "measured"
    return report


def summary(report: dict) -> str:
    """One honest sentence for the interface."""
    if report.get("result") != "measured":
        return (
            "Not enough usable samples to measure accuracy "
            f"(tracking available {report.get('tracking_availability', 0):.0%})."
        )
    best = report["affine_9"]["evaluation"]
    return (
        f"Median error {best['median_px']} px ({best['median_share_of_diagonal']:.0%} of the "
        f"screen diagonal), 90 % within {best['p90_px']} px; the right one of 9 screen regions "
        f"{best['region_3x3_accuracy']:.0%} of the time; tracking available "
        f"{report['tracking_availability']:.0%}. One person, one session: not a general "
        "accuracy figure."
    )
