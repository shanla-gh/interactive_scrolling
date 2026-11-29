"""Live passive gaze: face observation -> features -> calibrated screen point -> filtered point.

``GazeEngine.update`` runs on the UI thread at the face worker's rate (at most 15 per second)
and costs well under a millisecond. Its result is only drawn. States:

* ``off`` - eye tracking is switched off;
* ``calibration required`` - features exist but there is no valid calibration;
* ``tracking`` - a filtered screen point exists (it may lie outside the screen: looking away);
* ``low quality`` - the quality gate rejected the observation (the reason says why);
* ``unavailable`` - no face observation for a while.

Raw estimates, filtered estimates and anything the display interpolates are kept apart:
``raw_point`` is the model output of this observation, ``point`` the filter output.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from interactive_scrolling.gaze.calibration_store import Calibration
from interactive_scrolling.gaze.features import GazeFeatures, extract
from interactive_scrolling.gaze.filters import FixationFilter, default_filter
from interactive_scrolling.vision.face_tracker import FaceObservation

STALE_S = 0.5
"""Without a usable observation for this long the gaze is unknown (the marker disappears)."""
OFF_SCREEN_LIMIT = 1.0
"""Points further than this many screen sizes outside the screen are model failures, not
looking away."""


class State:
    OFF = "off"
    CALIBRATION_REQUIRED = "calibration required"
    TRACKING = "tracking"
    LOW_QUALITY = "low quality"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class GazeSample:
    state: str
    t: float
    point: tuple[float, float] | None = None
    """Filtered estimate, global logical screen coordinates (Qt)."""
    raw_point: tuple[float, float] | None = None
    reason: str = ""
    features: GazeFeatures | None = None
    on_screen: bool = False
    uncertainty_px: float | None = None
    """The calibration's evaluation error (median, pixels) when known."""


@dataclass
class GazeEngine:
    calibration: Calibration | None = None
    enabled: bool = False
    filter: FixationFilter = field(default_factory=default_filter)
    last: GazeSample = field(default_factory=lambda: GazeSample(State.OFF, 0.0))
    _last_valid_t: float | None = None
    updates: int = 0
    valid_updates: int = 0

    def set_calibration(self, calibration: Calibration | None) -> None:
        self.calibration = calibration
        self.filter.reset()

    def reset(self) -> None:
        self.filter.reset()
        self._last_valid_t = None
        self.last = GazeSample(State.OFF if not self.enabled else State.UNAVAILABLE, 0.0)

    def update(self, t: float, face: FaceObservation | None, image_aspect: float) -> GazeSample:
        """One face observation (``None``: no face found in the frame)."""
        if not self.enabled:
            self.last = GazeSample(State.OFF, t)
            return self.last
        self.updates += 1
        features = extract(face, image_aspect)
        if features is None or not features.valid:
            self.filter.update(t, None)
            reason = "no face" if features is None else features.reason
            stale = self._last_valid_t is None or t - self._last_valid_t > STALE_S
            state = State.UNAVAILABLE if features is None and stale else State.LOW_QUALITY
            self.last = GazeSample(state, t, reason=reason, features=features)
            return self.last
        calibration = self.calibration
        if calibration is None:
            self.last = GazeSample(State.CALIBRATION_REQUIRED, t, features=features)
            return self.last
        raw = calibration.predict_global(features)
        if raw is None or not all(math.isfinite(v) for v in raw) or not calibration.plausible(raw):
            self.filter.update(t, None)
            self.last = GazeSample(State.LOW_QUALITY, t, reason="estimate out of range")
            return self.last
        point = self.filter.update(t, raw)
        self._last_valid_t = t
        self.valid_updates += 1
        self.last = GazeSample(
            State.TRACKING,
            t,
            point=point,
            raw_point=raw,
            features=features,
            on_screen=point is not None and calibration.on_screen(point),
            uncertainty_px=calibration.evaluation_median_px,
        )
        return self.last

    def tick(self, t: float) -> GazeSample:
        """Called without a new observation: the estimate expires after ``STALE_S``."""
        last = self.last
        if last.state == State.TRACKING and t - last.t > STALE_S:
            self.filter.reset()
            self.last = GazeSample(State.UNAVAILABLE, t, reason="no recent face observation")
        return self.last
