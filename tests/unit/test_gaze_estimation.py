"""Screen-space gaze estimation (Brief 011): features, quality gate, estimators, filters and
calibration mathematics. Synthetic observations come from the physically based simulator
(``scripts/gaze_simulator.py``); they test the mathematics, not human accuracy."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

if not (ROOT / "models" / "face_landmarker.task").is_file():
    pytest.skip("face model not downloaded (synthetic face mesh)", allow_module_level=True)

from gaze_simulator import Noise, Pose, Setup, Simulator  # noqa: E402
from interactive_scrolling.gaze import calibration as cal  # noqa: E402
from interactive_scrolling.gaze import filters as gf  # noqa: E402
from interactive_scrolling.gaze.features import Reason, extract  # noqa: E402
from interactive_scrolling.gaze.models import (  # noqa: E402
    PhysicalModel,
    RidgeModel,
    model_from_dict,
)

ASPECT = 720 / 1280


def observe(sim: Simulator, point, pose: Pose | None = None):  # type: ignore[no-untyped-def]
    return extract(sim.observe(point, pose or Pose()), ASPECT)


def test_iris_offsets_follow_the_screen_direction() -> None:
    sim = Simulator(noise=Noise(0, 0, 0))
    right = observe(sim, (1800, 540))
    left = observe(sim, (120, 540))
    top = observe(sim, (960, 60))
    bottom = observe(sim, (960, 1020))
    # The user's right: the iris moves to the person's right (negative offset_h).
    assert right.right.offset_h < 0 < left.right.offset_h
    assert top.right.offset_v < bottom.right.offset_v
    assert all(f.valid for f in (right, left, top, bottom))


@pytest.mark.parametrize(
    ("pose", "reason"),
    [
        (Pose(openness=0.2), Reason.CLOSED),
        (Pose(distance_cm=400.0), Reason.TOO_SMALL),
        (Pose(yaw_deg=45.0), Reason.HEAD_TURNED),
    ],
)
def test_quality_gate_rejects_unusable_observations(pose: Pose, reason: str) -> None:
    sim = Simulator(noise=Noise(0, 0, 0))
    f = observe(sim, (960, 540), pose)
    assert f is not None and not f.valid and f.reason == reason


def test_no_face_gives_no_features() -> None:
    assert extract(None) is None


def _calibrate(sim: Simulator, model, sweep: bool = True):  # type: ignore[no-untyped-def]
    samples = []
    s = sim.setup
    for index, (u, v) in enumerate(cal.CALIBRATION_POINTS):
        target = (u * s.screen_w_px, v * s.screen_h_px)
        for _ in range(8):
            samples.append(cal.Sample(index, target, observe(sim, target)))
    if sweep:
        target = (0.5 * s.screen_w_px, 0.5 * s.screen_h_px)
        for i in range(24):
            phase = 2 * math.pi * i / 24
            pose = Pose(
                head_x_cm=5 * math.sin(phase),
                distance_cm=55 + 6 * math.cos(phase),
                yaw_deg=10 * math.sin(phase + 1),
            )
            samples.append(cal.Sample(9, target, observe(sim, target, pose)))
    f, t, g = cal.arrays(samples)
    model.fit(f, t, g)
    return model


def test_physical_ray_compensates_head_movement_without_noise() -> None:
    setup = Setup()
    sim = Simulator(setup, noise=Noise(0, 0, 0))
    model = _calibrate(sim, PhysicalModel(px_per_cm=setup.screen_w_px / setup.screen_w_cm))
    for pose in (Pose(head_x_cm=5.0, head_y_cm=15.0), Pose(distance_cm=70.0), Pose(yaw_deg=12.0)):
        errors = [
            math.dist(model.predict(observe(sim, (u * 1920, v * 1080), pose)), (u * 1920, v * 1080))
            for u, v in cal.EVALUATION_POINTS
        ]
        # Noise-free and moved away from the calibration position: still within a few
        # centimetres (the head angle in the simulator equals the true angle).
        assert float(np.median(errors)) < 150, (pose, np.median(errors))


def test_model_round_trip() -> None:
    setup = Setup()
    sim = Simulator(setup, noise=Noise(0, 0, 0))
    physical = _calibrate(sim, PhysicalModel(px_per_cm=55.6))
    again = model_from_dict(physical.to_dict())
    f = observe(sim, (700, 300))
    assert np.allclose(physical.predict(f), again.predict(f))
    ridge = _calibrate(sim, RidgeModel(position=False), sweep=False)
    assert np.allclose(ridge.predict(f), model_from_dict(ridge.to_dict()).predict(f))
    with pytest.raises(ValueError):
        model_from_dict({"kind": "neural"})


def test_calibration_cleaning_removes_outliers_and_needs_enough_targets() -> None:
    sim = Simulator(noise=Noise(seed=3))
    samples = []
    for index, (u, v) in enumerate(cal.CALIBRATION_POINTS):
        target = (u * 1920, v * 1080)
        for _ in range(10):
            samples.append(cal.Sample(index, target, observe(sim, target)))
        # a glance elsewhere while the dot was shown
        samples.append(
            cal.Sample(index, target, observe(sim, (1920 - target[0], 1080 - target[1])))
        )
    kept, counts = cal.clean(samples)
    assert counts["outliers"] >= 5 and counts["kept"] == len(kept)
    _model, info = cal.fit(kept, family={"position": False, "quadratic": False})
    assert info["targets"] == 9 and info["samples"] == len(kept)
    few = [s for s in kept if s.target < 5]
    with pytest.raises(ValueError):
        cal.fit(few)


def test_metrics_and_video_grid() -> None:
    truth = np.array([[100.0, 100.0], [960.0, 540.0], [1800.0, 1000.0]])
    pred = truth + np.array([[30.0, 40.0], [0.0, 0.0], [math.nan, math.nan]])
    m = cal.metrics(pred, truth, (1920, 1080), (660, 7, 600, 1066))
    assert m["median_px"] == 25.0 and m["unknown_share"] == pytest.approx(0.333, abs=1e-3)
    assert m["region_3x3_accuracy"] == 1.0
    grid = cal.video_grid((660, 7, 600, 1066))
    assert len(grid) == 9 and grid[4] == pytest.approx((960, 540))
    assert cal.metrics(np.empty((0, 2)), np.empty((0, 2)), (1920, 1080))["samples"] == 0


def test_fixation_filter_holds_still_and_follows_confirmed_saccades() -> None:
    rng = np.random.default_rng(0)
    f = gf.default_filter()
    out = None
    t = 0.0
    for _ in range(15):
        out = f.update(t, (500 + rng.normal(0, 60), 400 + rng.normal(0, 60)))
        t += 1 / 15
    assert out is not None and math.dist(out, (500, 400)) < 60
    # One outlier does not move the point.
    held = f.update(t, (1500, 900))
    assert math.dist(held, out) < 30
    t += 1 / 15
    # A confirmed jump starts a new fixation.
    moved = f.update(t, (1500, 900))
    t += 1 / 15
    assert math.dist(moved, (1500, 900)) < 100
    # A long gap resets the filter: nothing is blended across it.
    t += 1.0
    assert f.update(t, None) is None
    assert f.update(t + 0.05, (200, 200)) == (200, 200)


@pytest.mark.parametrize(
    "filt",
    [gf.EmaFilter(), gf.MedianFilter(), gf.OneEuroFilter(), gf.KalmanFilter(), gf.NoFilter()],
)
def test_every_filter_converges_on_a_still_point(filt) -> None:  # type: ignore[no-untyped-def]
    out = None
    for i in range(60):
        out = filt.update(i / 15, (800.0, 300.0))
    assert out is not None and math.dist(out, (800, 300)) < 1.0
