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

Brief 012 (measured on the Director's recordings): the blink score recovers over several
frames after a blink, and partly closed eyes look like a downward gaze to a model that uses
eye openness, so observations are held back for ``BLINK_HOLD_S`` after a closed-eye frame, and
an observation whose inputs lie outside the calibrated range is reported as low quality
instead of being extrapolated.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from interactive_scrolling.gaze.calibration_store import Calibration
from interactive_scrolling.gaze.features import GazeFeatures, Reason, extract
from interactive_scrolling.gaze.filters import OneEuroFilter, engine2_filter
from interactive_scrolling.vision.face_tracker import FaceObservation

STALE_S = 0.5
"""Without a usable observation for this long the gaze is unknown (the marker disappears)."""
BLINK_HOLD_S = 0.2
"""After a closed-eye observation, further observations are not used for this long."""

POSITION_SCALE_RATIO = 1.25
"""The face is this much nearer or further (face-scale ratio) than at calibration ..."""
POSITION_SHIFT = 0.12
"""... or moved this far in the camera image (share of the image)."""
POSITION_TAU_S = 2.0
"""Both judged on a slow average, so a brief lean does not count."""
POSITION_CHANGED = (
    "your viewing position changed since calibration; recalibrate if the point is off"
)
OUTSIDE_RANGE = "outside the calibrated range (eyes partly closed, head turned or moved)"
BLINK_RECOVERY = "blinking or recovering from a blink"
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
    filter: OneEuroFilter = field(default_factory=engine2_filter)
    last: GazeSample = field(default_factory=lambda: GazeSample(State.OFF, 0.0))
    _last_valid_t: float | None = None
    blink_hold_s: float = BLINK_HOLD_S
    _blink_until: float = -1.0
    position_changed: bool = False
    """Brief 012 (CP 80.5): the average face scale or position differs clearly from the
    calibration's. Only a hint; the calibration is never adapted from unlabelled viewing."""
    _face_avg: tuple[float, float, float] | None = None
    _face_t: float | None = None
    updates: int = 0
    valid_updates: int = 0

    def set_calibration(self, calibration: Calibration | None) -> None:
        self.calibration = calibration
        self.filter.reset()
        self._face_avg = None
        self.position_changed = False

    def reset(self) -> None:
        self.filter.reset()
        self._last_valid_t = None
        self._blink_until = -1.0
        self.last = GazeSample(State.OFF if not self.enabled else State.UNAVAILABLE, 0.0)

    def update(self, t: float, face: FaceObservation | None, image_aspect: float) -> GazeSample:
        """One face observation (``None``: no face found in the frame)."""
        if not self.enabled:
            self.last = GazeSample(State.OFF, t)
            return self.last
        return self.update_features(t, extract(face, image_aspect))

    def update_features(self, t: float, features: GazeFeatures | None) -> GazeSample:
        """One observation's features (``None``: no face found); recordings use this."""
        if not self.enabled:
            self.last = GazeSample(State.OFF, t)
            return self.last
        self.updates += 1
        if features is not None and features.reason == Reason.CLOSED:
            self._blink_until = t + self.blink_hold_s
        if features is not None and features.valid and t < self._blink_until:
            self.filter.update(t, None)
            self.last = GazeSample(State.LOW_QUALITY, t, reason=BLINK_RECOVERY, features=features)
            return self.last
        if features is not None and features.valid:
            self._track_position(t, features)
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
        if raw is None or not all(math.isfinite(v) for v in raw):
            self.filter.update(t, None)
            self.last = GazeSample(State.LOW_QUALITY, t, reason=OUTSIDE_RANGE, features=features)
            return self.last
        if not calibration.plausible(raw):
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

    def _track_position(self, t: float, f: GazeFeatures) -> None:
        calibration = self.calibration
        face = calibration.summary.get("face") if calibration is not None else None
        if not face:
            self.position_changed = False
            return
        now = (f.face_scale, f.face_x, f.face_y)
        if self._face_avg is None or self._face_t is None or t - self._face_t > 1.0:
            self._face_avg = now
        else:
            a = 1.0 - math.exp(-(t - self._face_t) / POSITION_TAU_S)
            self._face_avg = tuple(
                p + a * (c - p) for p, c in zip(self._face_avg, now, strict=True)
            )  # type: ignore[assignment]
        self._face_t = t
        scale, x, y = self._face_avg
        ratio = scale / max(1e-6, float(face["scale"]))
        shift = math.hypot(x - float(face["x"]), y - float(face["y"]))
        self.position_changed = (
            ratio > POSITION_SCALE_RATIO
            or ratio < 1 / POSITION_SCALE_RATIO
            or shift > POSITION_SHIFT
        )

    def tick(self, t: float) -> GazeSample:
        """Called without a new observation: the estimate expires after ``STALE_S``."""
        last = self.last
        if last.state == State.TRACKING and t - last.t > STALE_S:
            self.filter.reset()
            self.last = GazeSample(State.UNAVAILABLE, t, reason="no recent face observation")
        return self.last
