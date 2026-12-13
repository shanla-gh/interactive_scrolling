"""The Computer Vision Engine: one owner for the perception modules (Brief 016A, M153).

Before Brief 016A the vision modules were composed inside the main window (a Qt widget): it
created the pipeline, the two optional inference workers, decided when the face worker ran
(from four unrelated feature flags) and shut them down. That made the composition untestable
without Qt, gave no single place that knows which perception modules exist and what state they
are in, and mixed product presentation with perception lifecycle.

``ComputerVisionEngine`` owns that composition and nothing else:

* the **primary path** (``VisionPipeline``): camera, frame truth, hand perception, motion and
  gesture interpretation - latest-frame processing, never waits for an optional module;
* **optional modules** on their own threads and schedules (``AuxiliaryWorker``): face landmarks
  (used by gaze, eye analytics and two visual effects) and person segmentation (Broadcast
  transparency). Each receives a read-only view of a frame after hand processing; a failing or
  slow optional module cannot stall or disable the primary path;
* **consumers**: an optional module runs only while at least one named consumer wants it
  (``set_consumer``), so "who keeps the face model running" is explicit and observable;
* **status**: ``modules()`` reports every module's measured state for Diagnostics.

It never dispatches an action: gesture events leave through ``on_gesture_event`` to the Action
Router, which owns permissions, playback, browser commands and acknowledgements.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from interactive_scrolling.config.settings import MotionSettings
from interactive_scrolling.core.auxiliary import AuxiliaryWorker, AuxResult, Processor
from interactive_scrolling.core.pipeline import (
    CameraFactory,
    CameraState,
    PipelineListener,
    TrackerFactory,
    TrackerState,
    VisionPipeline,
)
from interactive_scrolling.gestures.engine import GestureEngine
from interactive_scrolling.gestures.types import GestureEvent

log = logging.getLogger(__name__)

OPTIONAL_RATE_HZ = 15.0
"""Optional modules run at most this often (the hand path runs at the camera's rate)."""


@dataclass(frozen=True, slots=True)
class ModuleStatus:
    """Measured state of one CVE module. ``None`` values mean "no measurement yet"."""

    name: str
    title: str
    optional: bool
    state: str
    """off, loading, running, unavailable, stopped (camera), ready (model loaded, no frames)."""
    rate_hz: float | None
    inference_ms: float | None
    result_age_ms: float | None
    detail: str = ""


class ComputerVisionEngine:
    def __init__(
        self,
        listener: PipelineListener,
        camera_factory: CameraFactory,
        tracker_factory: TrackerFactory | None,
        motion_settings: MotionSettings | None = None,
        inference_max_width: int | None = None,
        gesture_engine: GestureEngine | None = None,
        on_gesture_event: Callable[[GestureEvent], None] | None = None,
        progress: Callable[[str], None] | None = None,
        segmenter_factory: Callable[[], Processor[Any]] | None = None,
        face_factory: Callable[[], Processor[Any]] | None = None,
        on_face_result: Callable[[AuxResult[Any]], None] | None = None,
    ) -> None:
        self.pipeline = VisionPipeline(
            listener=listener,
            camera_factory=camera_factory,
            tracker_factory=tracker_factory,
            motion_settings=motion_settings,
            inference_max_width=inference_max_width,
            gesture_engine=gesture_engine,
            on_gesture_event=on_gesture_event,
            progress=progress,
        )
        self.segmentation: AuxiliaryWorker[Any] | None = None
        if segmenter_factory is not None:
            self.segmentation = AuxiliaryWorker(
                "segmentation", segmenter_factory, max_fps=OPTIONAL_RATE_HZ
            )
            self.pipeline.add_frame_tap(self.segmentation.submit)
        self.face: AuxiliaryWorker[Any] | None = None
        if face_factory is not None:
            self.face = AuxiliaryWorker(
                "face landmarks", face_factory, max_fps=OPTIONAL_RATE_HZ, on_result=on_face_result
            )
            self.pipeline.add_frame_tap(self.face.submit)
        self._consumers: dict[str, set[str]] = {"face": set(), "segmentation": set()}
        self._shut_down = False

    # ------------------------------------------------------------------ optional modules

    def _worker(self, module: str) -> AuxiliaryWorker[Any] | None:
        if module == "face":
            return self.face
        if module == "segmentation":
            return self.segmentation
        raise ValueError(f"unknown optional module {module!r}")

    def set_consumer(self, module: str, consumer: str, wanted: bool) -> None:
        """Declare whether ``consumer`` (a feature such as ``"gaze"``) needs ``module``. The
        module runs while at least one consumer needs it; its model is closed otherwise."""
        consumers = self._consumers[module]
        if wanted:
            consumers.add(consumer)
        else:
            consumers.discard(consumer)
        worker = self._worker(module)
        if worker is not None and worker.enabled != bool(consumers):
            worker.set_enabled(bool(consumers))

    def consumers(self, module: str) -> tuple[str, ...]:
        return tuple(sorted(self._consumers[module]))

    # ------------------------------------------------------------------ status

    def modules(self) -> list[ModuleStatus]:
        """Every module with its measured state (for Diagnostics; never invented values)."""
        p = self.pipeline
        m = p.metrics()
        running = m.camera_state is CameraState.RUNNING
        truth = p.frame_truth_snapshot()
        camera_detail = ""
        if truth is not None and truth.unique_fps is not None:
            camera_detail = f"{truth.unique_fps:.1f} unique of {truth.delivered_fps:.1f} delivered"
        out = [
            ModuleStatus(
                "camera",
                "Camera",
                False,
                m.camera_state.value,
                round(m.capture_fps, 1) if running else None,
                None,
                None,
                camera_detail,
            )
        ]
        hand_state = {
            TrackerState.READY: "running" if running else "ready",
            TrackerState.LOADING: "loading",
            TrackerState.NOT_LOADED: "loading",
            TrackerState.UNAVAILABLE: "unavailable",
        }[m.tracker_state]
        out.append(
            ModuleStatus(
                "hand",
                "Hand perception",
                False,
                hand_state,
                round(m.processing_fps, 1) if running else None,
                None if m.inference_ms is None else round(m.inference_ms, 1),
                None if m.latency_ms is None or not running else round(m.latency_ms, 1),
            )
        )
        gesture_ms = p.gesture_ms_mean
        out.append(
            ModuleStatus(
                "motion",
                "Motion & gestures",
                False,
                "running" if running and hand_state == "running" else "off",
                None,
                None if gesture_ms is None else round(gesture_ms, 3),
                None,
            )
        )
        for name, title in (("face", "Face landmarks"), ("segmentation", "Segmentation")):
            worker = self._worker(name)
            if worker is None:
                out.append(ModuleStatus(name, title, True, "not in this build", None, None, None))
                continue
            active = worker.state == "running" and running
            inference = worker.inference.mean()
            age = worker.result_age.percentile(50)
            users = ", ".join(self.consumers(name))
            out.append(
                ModuleStatus(
                    name,
                    title,
                    True,
                    worker.state,
                    round(worker.result_rate.rate(), 1) if active else None,
                    None if inference is None or not active else round(inference, 1),
                    None if age is None or not active else round(age, 1),
                    worker.message or (f"for {users}" if users else ""),
                )
            )
        return out

    # ------------------------------------------------------------------ lifecycle

    def shutdown(self, timeout_s: float = 5.0) -> bool:
        """Stop the optional modules, then the primary path. Returns ``True`` when the pipeline
        threads exited. Idempotent."""
        if self._shut_down:
            return True
        self._shut_down = True
        for worker in (self.segmentation, self.face):
            if worker is not None:
                worker.shutdown()
        clean = self.pipeline.shutdown(timeout_s=timeout_s)
        if not clean:
            log.error("Pipeline did not shut down cleanly.")
        return clean
