"""The Director's gaze recording format and its evaluator, on a synthetic recording (Brief 011).
Checks the tooling, never human accuracy."""

from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

if not (ROOT / "models" / "face_landmarker.task").is_file():
    pytest.skip("face model not downloaded (synthetic face mesh)", allow_module_level=True)

import evaluate_gaze_recording as ev  # noqa: E402
import record_gaze  # noqa: E402
from gaze_simulator import Noise, Pose, Setup, Simulator  # noqa: E402
from interactive_scrolling.gaze.features import extract, to_dict  # noqa: E402


def synthetic_recording() -> dict:
    setup = Setup()
    sim = Simulator(setup, noise=Noise(0.3, 0.4, 0.75, seed=7))
    rng = random.Random(7)
    steps = record_gaze.protocol(setup.screen_w_px, setup.screen_h_px, rng)
    samples = []
    t = 0.0
    for index, (segment, _, target, seconds) in enumerate(steps):
        n = int(seconds * 15)
        for k in range(n):
            pose = Pose()
            looking = target
            if segment == "calibration_sweep" or segment == "head_moves_eyes_fixed":
                pose = Pose(head_x_cm=4 * ((k % 10) / 10 - 0.5), yaw_deg=8 * ((k % 7) / 7 - 0.5))
            if segment == "blinks" and k % 3 == 0:
                pose = Pose(openness=0.2)
            if segment == "look_away":
                looking = (setup.screen_w_px * 2.6, setup.screen_h_px * 2.2)
            if segment == "distance_far":
                pose = Pose(distance_cm=72)
            if segment == "distance_near":
                pose = Pose(distance_cm=45)
            features = extract(sim.observe(looking, pose), setup.image_h / setup.image_w)
            samples.append(
                {
                    "t": round(t, 3),
                    "step": index,
                    "segment": segment,
                    "since_s": round(k / 15, 3),
                    "target": list(target) if target else None,
                    "features": to_dict(features) if features else None,
                }
            )
            t += 1 / 15
    return {
        "session": "synthetic",
        "complete": True,
        "screen": {
            "width": setup.screen_w_px,
            "height": setup.screen_h_px,
            "device_pixel_ratio": 1.0,
            "physical_width_mm": setup.screen_w_cm * 10,
            "physical_height_mm": setup.screen_h_cm * 10,
        },
        "samples": samples,
    }


def test_protocol_covers_the_requested_conditions() -> None:
    segments = {s[0] for s in record_gaze.protocol(1920, 1080, random.Random(1))}
    assert {
        "calibration",
        "calibration_sweep",
        "evaluation",
        "short",
        "corners",
        "transitions",
        "transitions_vertical",
        "head_moves_eyes_fixed",
        "blinks",
        "look_away",
        "return",
        "distance_far",
        "distance_near",
    } <= segments


def test_evaluator_scores_every_condition_on_a_synthetic_recording() -> None:
    data = synthetic_recording()
    data["short_rect"] = [0, 0, 1920, 1080]
    report = ev.evaluate(data)
    assert set(report["models"]) == {ev.BRIEF011, ev.ENGINE2}
    engine2 = report["models"][ev.ENGINE2]
    assert engine2["evaluation"]["fixation"]["median_px"] < 300
    assert engine2["evaluation"]["per_sample"]["coverage"] > 0.8
    assert "vertical_thirds" in engine2["evaluation"]["fixation"]
    replay = engine2["engine_replay"]
    assert replay["blinks"]["hidden_reasons"]  # closed eyes are never shown
    assert replay["look_away"]["shown_share"] < 0.6
    assert replay["transitions"]["shown_share"] > 0.5
    assert engine2["short"]["video_samples"] > 0
    assert engine2["inputs"]["x"] and engine2["inputs"]["y"]


def test_the_recorder_steps_through_the_protocol_and_records_features(qtbot, monkeypatch) -> None:
    """The recorder loop with a fake camera and a simulated face that looks at each dot (the
    real webcam is not used: it would record whoever sits at the computer)."""
    import numpy as np

    sim = Simulator(Setup(), noise=Noise(0.3, 0.4, 0.75, seed=3))
    state: dict = {"recorder": None}

    class FakeCamera:
        def __init__(self, *args) -> None:  # type: ignore[no-untyped-def]
            pass

        def read(self):  # type: ignore[no-untyped-def]
            return True, np.zeros((720, 1280, 3), dtype=np.uint8)

        def set(self, *args) -> bool:  # type: ignore[no-untyped-def]
            return True

        def release(self) -> None:
            pass

    class FakeTracker:
        def __init__(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
            pass

        def process(self, image, timestamp_ms):  # type: ignore[no-untyped-def]
            rec = state["recorder"]
            _, _, target, _ = rec.steps[max(0, rec.index)]
            return sim.observe(target, Pose()) if target else None

        def close(self) -> None:
            pass

    real_protocol = record_gaze.protocol
    monkeypatch.setattr(record_gaze.cv2, "VideoCapture", FakeCamera)
    monkeypatch.setattr(record_gaze, "MediaPipeFaceTracker", FakeTracker)
    monkeypatch.setattr(
        record_gaze,
        "protocol",
        lambda w, h, rng: [(s, t, p, 0.08) for s, t, p, _ in real_protocol(w, h, rng)],
    )
    recorder = record_gaze.Recorder(0, seed=1)
    state["recorder"] = recorder
    qtbot.addWidget(recorder)
    recorder.start()
    qtbot.waitUntil(lambda: recorder.index >= len(recorder.steps), timeout=20000)
    segments = {s["segment"] for s in recorder.samples}
    assert {"calibration", "evaluation", "look_away", "distance_near"} <= segments
    assert not recorder.aborted
    assert all("brightness" in s and "features_hi" in s for s in recorder.samples)
    with_face = [s for s in recorder.samples if s["features"] is not None]
    assert with_face and all("image" not in s and "landmarks" not in s for s in recorder.samples)
