"""The per-frame hand stage shared by the live pipeline and offline replay (Brief 016A, M153).

Before 016A the replay built its motion analyzer with default settings while the live pipeline
used the app's; both now run ``cve.hand_stage.HandStage`` and pass their settings through it.
"""

from __future__ import annotations

import numpy as np

from interactive_scrolling.config.settings import MotionSettings
from interactive_scrolling.core.pipeline import VisionPipeline
from interactive_scrolling.cve import hand_stage
from interactive_scrolling.cve.hand_stage import HandStage, inference_input
from interactive_scrolling.research import replay as replay_module
from interactive_scrolling.research.replay import VideoFrame, process_frames, replay


class RecordingTracker:
    """Records what the stage hands to the tracker; finds no hands."""

    def __init__(self) -> None:
        self.calls: list[tuple[tuple[int, ...], int]] = []
        self.closed = False

    def process(self, image_rgb: np.ndarray, timestamp_ms: int) -> list:
        self.calls.append((image_rgb.shape, timestamp_ms))
        return []

    def close(self) -> None:
        self.closed = True


def frames(n: int = 3, width: int = 1280, height: int = 720) -> list[VideoFrame]:
    image = np.zeros((height, width, 3), np.uint8)
    return [VideoFrame(i, 1_000_000_000 + i * 33_333_333, image) for i in range(n)]


def test_inference_input_downscales_keeping_the_aspect_and_never_upscales() -> None:
    image = np.zeros((720, 1280, 3), np.uint8)
    assert inference_input(image, 640).shape == (360, 640, 3)
    assert inference_input(image, None) is image
    assert inference_input(image, 1920) is image


def test_stage_passes_the_downscaled_frame_and_millisecond_time_to_the_tracker() -> None:
    tracker = RecordingTracker()
    stage = HandStage(None, 640)
    stage.infer(tracker, np.zeros((720, 1280, 3), np.uint8), 2_500_000_000)
    assert tracker.calls == [((360, 640, 3), 2500)]


def test_stage_observation_keeps_the_full_frame_coordinates() -> None:
    tracking, motion = HandStage().observe(7, 123, 1280, 720, ())
    assert (tracking.frame_index, tracking.timestamp_ns) == (7, 123)
    assert (tracking.image_width, tracking.image_height) == (1280, 720)
    assert motion is not None


def test_live_pipeline_and_replay_use_the_given_motion_settings(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    mine = MotionSettings(moving_threshold_palms_per_s=0.9)
    seen: list[object] = []

    class Spy(HandStage):
        def __init__(self, motion_settings=None, inference_max_width=None) -> None:  # type: ignore[no-untyped-def]
            seen.append(motion_settings)
            super().__init__(motion_settings, inference_max_width)

    monkeypatch.setattr(hand_stage, "HandStage", Spy)
    tracker = RecordingTracker()
    out = list(process_frames(iter(frames()), lambda: tracker, motion_settings=mine))
    assert len(out) == 3 and tracker.closed
    replay(iter(frames()), RecordingTracker, motion_settings=mine)
    assert seen == [mine, mine]
    assert replay_module.process_frames is process_frames  # replay goes through the same path

    pipeline = VisionPipeline(
        listener=object(),  # type: ignore[arg-type]
        camera_factory=lambda: None,  # type: ignore[arg-type,return-value]
        tracker_factory=None,
        motion_settings=mine,
    )
    assert pipeline._hand_stage.analyzer._settings is mine


def test_replay_downscales_like_the_live_pipeline() -> None:
    tracker = RecordingTracker()
    replay(iter(frames(2)), lambda: tracker, inference_max_width=640)
    assert [shape for shape, _ in tracker.calls] == [(360, 640, 3), (360, 640, 3)]
