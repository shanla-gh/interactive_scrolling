"""Brief 016A (M153): the Computer Vision Engine's composition, module independence and status."""

from __future__ import annotations

import numpy as np

from interactive_scrolling.config.settings import CameraSettings
from interactive_scrolling.cve.engine import ComputerVisionEngine
from tests.helpers import ScriptedTracker, camera_factory, wait_until
from tests.integration.test_pipeline import moving_hand_script

SETTINGS = CameraSettings(index=0, width=320, height=240, fps=30)


class Listener:
    def __init__(self) -> None:
        self.frames: list = []

    def on_frame(self, frame) -> None:  # type: ignore[no-untyped-def]
        self.frames.append(frame)

    def on_camera_state(self, state, message, session) -> None:  # type: ignore[no-untyped-def]
        pass

    def on_tracker_state(self, state, message) -> None:  # type: ignore[no-untyped-def]
        pass


class FakeProcessor:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0
        self.closed = False

    def process(self, image_rgb: np.ndarray, timestamp_ms: int) -> int:
        self.calls += 1
        if self.fail:
            raise RuntimeError("model crashed")
        assert not image_rgb.flags.writeable  # a read-only view of the shared frame
        return timestamp_ms

    def close(self) -> None:
        self.closed = True


def make(face=None, segmentation=None):  # type: ignore[no-untyped-def]
    listener = Listener()
    engine = ComputerVisionEngine(
        listener,
        camera_factory(),
        lambda: ScriptedTracker(moving_hand_script),
        face_factory=face,
        segmenter_factory=segmentation,
    )
    return engine, listener


def test_optional_module_runs_only_while_a_consumer_needs_it() -> None:
    processors: list[FakeProcessor] = []

    def factory() -> FakeProcessor:
        processors.append(FakeProcessor())
        return processors[-1]

    engine, listener = make(face=factory)
    engine.pipeline.launch()
    try:
        assert engine.face is not None and not engine.face.enabled
        engine.pipeline.start_camera(SETTINGS)
        assert wait_until(lambda: len(listener.frames) >= 5)
        assert processors == []  # nobody needs face landmarks: the model is never loaded
        engine.set_consumer("face", "gaze", True)
        engine.set_consumer("face", "eye overlay", True)
        assert wait_until(lambda: bool(processors) and processors[0].calls >= 2)
        engine.set_consumer("face", "gaze", False)
        assert engine.face.enabled  # the eye overlay still needs it
        assert engine.consumers("face") == ("eye overlay",)
        engine.set_consumer("face", "eye overlay", False)
        assert not engine.face.enabled
        assert wait_until(lambda: processors[0].closed)
    finally:
        assert engine.shutdown()
    assert engine.shutdown()  # idempotent


def test_two_consumers_of_segmentation_do_not_override_each_other() -> None:
    engine, _ = make(segmentation=FakeProcessor)
    try:
        engine.set_consumer("segmentation", "studio sharing", True)
        engine.set_consumer("segmentation", "broadcast", True)
        engine.set_consumer("segmentation", "broadcast", False)  # the overlay was hidden
        assert engine.segmentation is not None and engine.segmentation.enabled
    finally:
        engine.shutdown()


def test_failing_optional_module_does_not_stop_hand_processing() -> None:
    engine, listener = make(face=lambda: FakeProcessor(fail=True))
    engine.pipeline.launch()
    try:
        engine.set_consumer("face", "gaze", True)
        engine.pipeline.start_camera(SETTINGS)
        assert wait_until(lambda: engine.face is not None and engine.face.state == "unavailable")
        seen = len(listener.frames)
        assert wait_until(lambda: len(listener.frames) >= seen + 10)
        status = {m.name: m for m in engine.modules()}
        assert status["face"].state == "unavailable"
        assert "model crashed" in status["face"].detail
        assert status["hand"].state == "running"
    finally:
        engine.shutdown()


def test_module_status_reports_measured_values_only() -> None:
    engine, listener = make()
    status = {m.name: m for m in engine.modules()}
    assert status["camera"].state == "stopped" and status["camera"].rate_hz is None
    assert status["face"].state == "not in this build"
    engine.pipeline.launch()
    try:
        engine.pipeline.start_camera(SETTINGS)
        assert wait_until(lambda: len(listener.frames) >= 30)
        assert wait_until(lambda: engine.modules()[0].rate_hz)
        status = {m.name: m for m in engine.modules()}
        assert status["camera"].state == "running"
        assert "unique of" in status["camera"].detail
        assert status["hand"].state == "running"
    finally:
        engine.shutdown()


def test_status_text_shows_measurements_and_flags_a_padding_camera() -> None:
    from interactive_scrolling.cve.camera_truth import FrameTruth
    from interactive_scrolling.cve.engine import ModuleStatus, status_lines

    modules = [
        ModuleStatus("camera", "Camera", False, "running", 30.0, None, None, "15.0 unique"),
        ModuleStatus("face", "Face landmarks", True, "off", None, None, None),
    ]
    truth = FrameTruth(
        frames=90,
        window_s=3.0,
        requested_fps=30.0,
        driver_reported_fps=30.0,
        delivered_fps=30.0,
        unique_fps=15.0,
        repeat_share=0.5,
        longest_repeat_run=1,
        arrival_interval_median_ms=33.3,
        arrival_interval_p95_ms=35.0,
        arrival_interval_max_ms=40.0,
        driver_interval_median_ms=33.3,
        brightness=None,
        unverifiable_frames=0,
    )
    text = "\n".join(status_lines(modules, truth))
    assert "Camera" in text and "30.0/s" in text and "15.0 unique" in text
    # An optional module that is off shows no invented numbers.
    face = next(line for line in text.splitlines() if "Face landmarks" in line)
    assert "/s" not in face and "ms" not in face
    assert "Unique          15.0 fps (50 % exact repeats" in text
    assert "Brightness      -" in text
    assert "padding" in text
    assert status_lines(modules, None)[-1].strip().startswith("Face landmarks")
