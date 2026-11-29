"""Gaze Engine 2.0 (Brief 012): per-axis model, eye details, calibrated range, blink hold-off,
Calibration 2.0 feedback and the accuracy map. Synthetic observations check mechanics only;
accuracy for people comes from the Director's recordings (GAZE_BENCHMARK_012.md)."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from interactive_scrolling.gaze import calibration as cal
from interactive_scrolling.gaze import calibration_store as store
from interactive_scrolling.gaze.axis_model import AxisModel, base_matrix, columns
from interactive_scrolling.gaze.engine import BLINK_RECOVERY, OUTSIDE_RANGE, GazeEngine, State
from interactive_scrolling.gaze.features import (
    EyeDetail,
    EyeFeatures,
    GazeFeatures,
    Reason,
    from_dict,
    to_dict,
)
from interactive_scrolling.gaze.models import model_from_dict

W, H = 1536, 864


def features(
    u: float, v: float, rng: np.random.Generator, noise: float = 0.003, detail: bool = False
) -> GazeFeatures:
    """A synthetic observation of a person looking at (u, v) (fractions of the screen) whose
    horizontal gaze shows in the iris offsets and vertical gaze in the eye openness, like the
    Director's recordings."""
    oh = 0.06 - 0.15 * u + rng.normal(0, noise)
    op = 0.98 - 0.06 * v + rng.normal(0, noise)
    ov = -0.02 - 0.01 * v + rng.normal(0, noise)
    d = EyeDetail(0.05 + 0.08 * v, 0.3 - 0.05 * v, 0.2, -oh, 0.3 * v) if detail else None
    return GazeFeatures(
        right=EyeFeatures(oh - 0.04, ov, op),
        left=EyeFeatures(oh + 0.04, ov, op - 0.02),
        yaw=rng.normal(3, 0.5),
        pitch=rng.normal(5, 0.5),
        roll=0.0,
        face_x=0.52,
        face_y=0.52,
        face_scale=0.088,
        valid=True,
        reason=Reason.OK,
        image_aspect=0.5625,
        right_detail=d,
        left_detail=d,
    )


def calibration_samples(rng: np.random.Generator, detail: bool = False) -> list[cal.Sample]:
    out = []
    for i, (u, v) in enumerate(cal.CALIBRATION_POINTS_2):
        for _ in range(15):
            out.append(cal.Sample(i, (u * W, v * H), features(u, v, rng, detail=detail)))
    for _ in range(30):  # head sweep: group after the last dot
        out.append(cal.Sample(13, (W / 2, H / 2), features(0.5, 0.5, rng, detail=detail)))
    return out


def fit(samples: list[cal.Sample]) -> AxisModel:
    f, t, g = cal.arrays(samples)
    model = AxisModel(sweep_group=13)
    model.fit(f, t, g)
    return model


def test_axis_model_maps_both_axes_and_round_trips() -> None:
    rng = np.random.default_rng(1)
    model = fit(calibration_samples(rng))
    assert model.inputs["x"] == ["ohR", "ohL"] and model.inputs["y"][:2] == ["op", "ov"]
    errors = [
        math.dist(model.predict(features(u, v, rng)), (u * W, v * H))  # type: ignore[arg-type]
        for u, v in cal.ACCURACY_POINTS
    ]
    assert np.median(errors) < 80
    again = model_from_dict(model.to_dict())
    f = features(0.3, 0.7, rng)
    assert np.allclose(again.predict(f), model.predict(f))


def test_eye_details_are_used_only_when_every_sample_has_them() -> None:
    rng = np.random.default_rng(2)
    without = fit(calibration_samples(rng))
    assert "cv" not in without.inputs["y"]
    base = base_matrix([features(0.5, 0.5, rng, detail=True)])
    assert np.isfinite(columns(base, ("cv", "ap", "lv"))).all()
    with_details = fit(calibration_samples(rng, detail=True))
    assert with_details.predict(features(0.5, 0.5, rng, detail=True)) is not None


def test_inputs_outside_the_calibrated_range_give_no_point() -> None:
    rng = np.random.default_rng(3)
    model = fit(calibration_samples(rng))
    squint = features(0.5, 0.5, rng)
    squint = replace(
        squint,
        right=replace(squint.right, openness=0.6),
        left=replace(squint.left, openness=0.6),
    )
    assert model.predict(squint) is None  # a partly closed eye is not "looking far down"
    assert model.predict_many([squint], checked=False)[0].tolist() != [math.nan, math.nan]


def _engine(model: AxisModel) -> GazeEngine:
    screen = store.ScreenInfo("s", 0, 0, W, H, 1.25, 344.0, 194.0)
    calibration = store.Calibration(model, screen, store.CameraInfo(0, 1280, 720), "now")
    return GazeEngine(calibration=calibration, enabled=True)


def test_engine_holds_back_observations_right_after_a_blink() -> None:
    rng = np.random.default_rng(4)
    engine = _engine(fit(calibration_samples(rng)))
    assert engine.update_features(0.0, features(0.5, 0.5, rng)).state == State.TRACKING
    closed = replace(features(0.5, 0.5, rng), valid=False, reason=Reason.CLOSED)
    assert engine.update_features(0.07, closed).state == State.LOW_QUALITY
    after = engine.update_features(0.13, features(0.5, 0.5, rng))
    assert after.state == State.LOW_QUALITY and after.reason == BLINK_RECOVERY
    assert after.point is None
    assert engine.update_features(0.40, features(0.5, 0.5, rng)).state == State.TRACKING


def test_engine_reports_out_of_range_inputs_as_low_quality() -> None:
    rng = np.random.default_rng(5)
    engine = _engine(fit(calibration_samples(rng)))
    f = features(0.5, 0.5, rng)
    f = replace(f, right=replace(f.right, offset_h=0.6), left=replace(f.left, offset_h=0.6))
    sample = engine.update_features(0.0, f)
    assert sample.state == State.LOW_QUALITY and sample.reason == OUTSIDE_RANGE


def test_engine_filter_adds_no_delay_to_a_jump() -> None:
    """One Euro: a confirmed gaze jump is followed at once (the Brief 011 fixation filter needed
    a second sample)."""
    rng = np.random.default_rng(6)
    engine = _engine(fit(calibration_samples(rng)))
    for i in range(10):
        engine.update_features(i / 15, features(0.2, 0.5, rng, noise=0.0))
    jumped = engine.update_features(10 / 15, features(0.8, 0.5, rng, noise=0.0))
    assert jumped.point is not None and jumped.point[0] > W / 2


def test_eye_details_survive_a_recording_round_trip() -> None:
    rng = np.random.default_rng(7)
    f = features(0.4, 0.6, rng, detail=True)
    again = from_dict(to_dict(f))
    assert again.right_detail is not None
    assert again.right_detail.corner_v == pytest.approx(f.right_detail.corner_v, abs=1e-4)  # type: ignore[union-attr]
    plain = to_dict(features(0.4, 0.6, rng))
    assert "rd" not in plain and from_dict(plain).right_detail is None


def test_calibration_feedback_names_measured_problems() -> None:
    rng = np.random.default_rng(8)
    still = calibration_samples(rng)[:-30]
    label, problems = cal.assess(still, 0.05)
    assert label == cal.Feedback.GOOD and problems == []
    moved = [
        replace(s, features=replace(s.features, face_scale=0.088 * (1 + 0.04 * s.target)))  # type: ignore[type-var]
        for s in still
    ]
    assert cal.Feedback.HEAD_MOVED in cal.assess(moved, 0.05)[1]
    dark = [replace(s, features=replace(s.features, valid=False)) for s in still[:120]] + still[
        120:
    ]  # type: ignore[type-var]
    assert cal.Feedback.LIGHTING in cal.assess(dark, 0.05)[1]
    assert cal.assess(still, 0.2)[0] == cal.Feedback.RECALIBRATE
    assert cal.assess(still, None)[0] == cal.Feedback.INSUFFICIENT


def test_accuracy_map_shows_targets_estimates_and_misses(qtbot) -> None:
    from interactive_scrolling.ui.gaze_accuracy_map import (
        AccuracyMapDialog,
        point_results,
        summary_text,
    )

    keys = [(100.0, 100.0)] * 4 + [(800.0, 400.0)] * 4 + [(1400.0, 800.0)] * 2
    pred = [(110.0, 130.0)] * 4 + [(780.0, 420.0)] * 4 + [(math.nan, math.nan)] * 2
    points = point_results(keys, pred, set())
    assert "estimate" in points[0] and "estimate" not in points[2]
    evaluation = {
        "fixation": {
            "median_px": 30.0,
            "x_median_abs_px": 15.0,
            "y_median_abs_px": 25.0,
            "x_bias_px": -5.0,
            "y_bias_px": 40.0,
            "vertical_thirds_accuracy": 1.0,
            "region_3x3_accuracy": 1.0,
        },
        "tracking_availability": 0.8,
        "jitter_px": 3.0,
    }
    text = summary_text(evaluation)
    assert "too low" in text and "Right third" in text
    dialog = AccuracyMapDialog(points, evaluation, (W, H), (500, 0, 486, 864))
    qtbot.addWidget(dialog)
    dialog.canvas.resize(480, 270)
    image = dialog.canvas.grab().toImage()
    # The target ring of the middle point is drawn (green) on the dark screen picture.
    rect, scale = dialog.canvas._frame()
    x, y = int(rect.x() + 800 * scale) + 6, int(rect.y() + 400 * scale)
    colour = image.pixelColor(x, y)
    assert colour.green() > colour.red()


def test_a_changed_viewing_position_is_reported_but_never_adapted() -> None:
    rng = np.random.default_rng(9)
    engine = _engine(fit(calibration_samples(rng)))
    engine.calibration.summary["face"] = {"scale": 0.088, "x": 0.52, "y": 0.52}  # type: ignore[union-attr]
    coef = engine.calibration.model.to_dict()  # type: ignore[union-attr]
    for i in range(30):
        engine.update_features(i / 15, features(0.5, 0.5, rng))
    assert not engine.position_changed
    for i in range(30, 150):  # leaning in: the face 40 % larger for 8 s
        engine.update_features(i / 15, replace(features(0.5, 0.5, rng), face_scale=0.123))
    assert engine.position_changed
    assert engine.calibration.model.to_dict() == coef  # type: ignore[union-attr]
