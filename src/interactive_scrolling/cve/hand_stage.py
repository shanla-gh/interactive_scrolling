"""The per-frame hand stage, shared by the live pipeline and offline replay (Brief 016A, M153).

Before Brief 016A the live pipeline (``core.pipeline``) and the research replay
(``research.replay``) each implemented the same per-frame steps - the optional inference
downscale, the tracker call with a millisecond timestamp, the ``TrackingResult`` and the motion
analysis - in two copies that had already drifted: replay built its motion analyzer with
default settings, the pipeline with the application's. A replay is only evidence about the
live engine if both run *the same code*, so both now call this stage.

The stage never dispatches anything and holds no product state.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

import cv2
import numpy as np

from interactive_scrolling.config.settings import MotionSettings
from interactive_scrolling.core.timing import NS_PER_MS
from interactive_scrolling.motion.analyzer import MotionAnalyzer, MotionFrame
from interactive_scrolling.vision.landmarks import HandObservation, TrackingResult


class HandLandmarkSource(Protocol):
    """Any hand tracker: the production MediaPipe tracker or a research candidate."""

    def process(self, image_rgb: np.ndarray, timestamp_ms: int) -> Sequence[HandObservation]: ...


def inference_input(image_rgb: np.ndarray, max_width: int | None) -> np.ndarray:
    """Optionally downscale the frame for inference. Landmarks are normalized, so the result
    is in the same coordinates as the full frame."""
    height, width = image_rgb.shape[:2]
    if max_width is None or width <= max_width:
        return image_rgb
    size = (max_width, max(1, round(height * max_width / width)))
    return cv2.resize(image_rgb, size, interpolation=cv2.INTER_AREA)


class HandStage:
    """Hand inference input, tracking result and motion analysis for one frame stream."""

    def __init__(
        self,
        motion_settings: MotionSettings | None = None,
        inference_max_width: int | None = None,
    ) -> None:
        self.analyzer = MotionAnalyzer(motion_settings)
        self.inference_max_width = inference_max_width

    def reset(self) -> None:
        self.analyzer.reset()

    def infer(
        self, tracker: HandLandmarkSource, image_rgb: np.ndarray, timestamp_ns: int
    ) -> tuple[HandObservation, ...]:
        """Run the tracker on the (optionally downscaled) frame. Exceptions propagate: the
        caller decides how to handle a failing tracker."""
        hands = tracker.process(
            inference_input(image_rgb, self.inference_max_width), timestamp_ns // NS_PER_MS
        )
        return tuple(hands)

    def observe(
        self,
        frame_index: int,
        timestamp_ns: int,
        width: int,
        height: int,
        hands: tuple[HandObservation, ...],
        inference_ms: float | None = None,
    ) -> tuple[TrackingResult, MotionFrame]:
        tracking = TrackingResult(
            frame_index=frame_index,
            timestamp_ns=timestamp_ns,
            image_width=width,
            image_height=height,
            hands=hands,
            inference_ms=inference_ms,
        )
        return tracking, self.analyzer.update(tracking)
