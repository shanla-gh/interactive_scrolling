"""The benchmark tooling scores what it claims (synthetic recordings, no camera)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from interactive_scrolling.config.settings import GestureSettings
from interactive_scrolling.gestures.diagnostics import LandmarkRecorder
from interactive_scrolling.vision.landmarks import TrackingResult
from tests.gesture_helpers import Hand, chain, make_observation, still, stroke

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from evaluate_gestures import Result, evaluate, load


def record(tmp_path: Path, segments: list[tuple[str, Hand, float]]) -> Path:
    recorder = LandmarkRecorder()
    recorder.start()
    t0 = 1.0
    for label, hand, seconds in segments:
        recorder.label(label, seconds)
        for i in range(int(seconds * 30)):
            t = i / 30
            position = hand.position(t)
            obs = () if position is None else (make_observation(hand.pose(t), position),)
            recorder.observe(TrackingResult(i, int((t0 + t) * 1e9), 1280, 720, obs))
        t0 += seconds + 1
    path = tmp_path / "gestures_test.json"
    path.write_text(json.dumps(recorder.stop()), encoding="utf-8")
    return path


def test_intentional_reversal_is_scored_for_both_directions(tmp_path: Path) -> None:
    # up (next), back, a pause near the start, then down (previous)
    path_up = chain(
        (0.0, still(640, 400)),
        (0.8, stroke((640, 400), (640, 300), 0.8, 0.2)),
        (1.3, stroke((640, 300), (640, 400), 1.3, 0.3)),
        (2.4, stroke((640, 400), (640, 500), 2.4, 0.2)),
        (2.9, stroke((640, 500), (640, 400), 2.9, 0.3)),
    )
    path = record(
        tmp_path,
        [
            (
                "calib_up",
                Hand(
                    chain((0.0, still(640, 400)), (0.8, stroke((640, 400), (640, 300), 0.8, 0.2)))
                ),
                2.0,
            ),
            ("eval_up_then_down", Hand(path_up), 4.0),
        ],
    )
    result = Result()
    evaluate(load(path), GestureSettings(), False, False, result, "t", False)
    row = result.rows["intentional reversal (up, then down)"]
    assert (row.expected, row.detected, row.false_triggers) == (4, 2, 0)
    assert not any("calib" in category for category in result.rows)


def test_gaze_calibration_fit_recovers_a_known_mapping() -> None:
    import numpy as np

    # Brief 010: the fitting moved from the script into the shared module.
    from interactive_scrolling.wellbeing import gaze_calibration as tool

    rng = np.random.default_rng(1)
    x = rng.normal(0, 0.1, (60, 5))
    truth = np.stack([800 + 4000 * x[:, 0] + 300 * x[:, 2], 450 + 3000 * x[:, 1]], axis=1)
    for quadratic in (False, True):
        coef = tool.fit(x, truth, quadratic, ridge=1e-9)
        predicted = tool.design(x, quadratic) @ coef
        assert np.abs(predicted - truth).max() < 1.0


def _synthetic_session(noise: float, seed: int = 2):  # type: ignore[no-untyped-def]
    """Features that map linearly to the target (plus noise): a stand-in for a person, used
    only to check the procedure's mechanics, never as an accuracy result."""
    import numpy as np

    from interactive_scrolling.wellbeing import gaze_calibration as gc

    rng = np.random.default_rng(seed)
    points = gc.targets()
    samples = []
    for index, target in enumerate(points):
        for _ in range(12):
            f = [
                (target.x - 0.5) * 0.4 + rng.normal(0, noise),
                (target.y - 0.5) * 0.3 + rng.normal(0, noise),
                0.0,
                0.0,
                0.0,
            ]
            samples.append((index, f))
        samples.append((index, None))  # one blink per target
    return gc, points, samples


def test_gaze_accuracy_is_scored_on_separate_evaluation_points() -> None:
    gc, points, samples = _synthetic_session(noise=0.002)
    report = gc.evaluate(samples, points, 1920, 1080)
    assert report["result"] == "measured"
    assert report["evaluation_samples"] == 8 * 12
    assert report["calibration_samples"] == 9 * 12
    assert abs(report["tracking_availability"] - 12 / 13) < 0.01
    for model in ("affine_9", "affine_5", "quadratic_9"):
        assert report[model]["evaluation"]["median_px"] < 40
        assert report[model]["evaluation"]["region_3x3_accuracy"] > 0.9
    # Evaluation targets are never calibration targets.
    assert not {(t.x, t.y) for t in points if t.phase == "evaluation"} & set(gc.CALIBRATION)
    assert "One person, one session" in gc.summary(report)


def test_noisier_estimates_give_larger_errors_and_too_few_samples_no_result() -> None:
    gc, points, samples = _synthetic_session(noise=0.03)
    noisy = gc.evaluate(samples, points, 1920, 1080)
    gc, points, clean_samples = _synthetic_session(noise=0.002)
    clean = gc.evaluate(clean_samples, points, 1920, 1080)
    assert (
        noisy["affine_9"]["evaluation"]["median_px"] > clean["affine_9"]["evaluation"]["median_px"]
    )
    sparse = [(i, f) for i, f in samples if f is None or i % 7 == 0][:15]
    report = gc.evaluate(sparse, points, 1920, 1080)
    assert report["result"] == "not enough usable samples"
    assert "Not enough usable samples" in gc.summary(report)
