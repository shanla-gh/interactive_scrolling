"""Eye and head features for screen-space gaze estimation, with an explicit quality gate.

Measured (face landmarker): eye corners, eyelids, iris centres (image coordinates), blink
scores, head yaw / pitch (from the model's transformation matrix). Derived here:

* per-eye iris offset along and across the eye, in eye widths (independent of the distance to
  the camera and of the image size);
* eye openness;
* head roll (eye-corner line);
* face position (midpoint between the eyes, normalized image coordinates) and face scale
  (distance between the eye centres, normalized image width) - they let a calibration
  compensate head translation and distance changes.

The gate rejects observations that cannot carry a meaningful gaze estimate instead of
inventing one: no face, eyes closed or blinking, face too small, head turned too far, the two
eyes disagreeing.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from interactive_scrolling.vision.face_tracker import FaceObservation
from interactive_scrolling.wellbeing.gaze import GazeEstimate, estimate_gaze

MIN_OPENNESS = 0.45
"""Below this (1 - blink score) for either eye the observation is a blink or closed eye."""
MIN_FACE_SCALE = 0.05
"""Distance between the eye centres below this share of the image width: too far away."""
MAX_HEAD_YAW = 35.0
MAX_HEAD_PITCH = 30.0
MAX_EYE_DISAGREEMENT = 0.18
"""Eye widths. Convergence, perspective and the visual-axis offset make the two eyes' iris
offsets differ by up to about 0.05 when both look at the same screen point, and landmark
noise adds about 0.05 (synthetic benchmark); a gap beyond 0.18 means a gross landmark error
(Brief 011: 0.10 rejected 44 % of ordinary synthetic samples)."""


class Reason:
    OK = "ok"
    NO_FACE = "no face"
    CLOSED = "eyes closed or blinking"
    TOO_SMALL = "face too small (too far from the camera)"
    HEAD_TURNED = "head turned too far"
    DISAGREE = "the two eyes disagree"


@dataclass(frozen=True, slots=True)
class EyeFeatures:
    offset_h: float
    offset_v: float
    openness: float


@dataclass(frozen=True, slots=True)
class GazeFeatures:
    right: EyeFeatures
    left: EyeFeatures
    yaw: float
    pitch: float
    roll: float
    face_x: float
    face_y: float
    face_scale: float
    valid: bool
    reason: str
    estimate: GazeEstimate | None = None
    image_aspect: float = 9 / 16
    """Camera image height / width (face position is normalized per axis)."""

    def vector(self, eye: str = "both", position: bool = True) -> np.ndarray:
        """Model input: iris offsets (mean of both eyes, or one eye) and head pose (degrees /
        30); with ``position`` also face position and scale (head translation, distance)."""
        if eye == "right":
            h, v = self.right.offset_h, self.right.offset_v
        elif eye == "left":
            h, v = self.left.offset_h, self.left.offset_v
        else:
            h = (self.right.offset_h + self.left.offset_h) / 2
            v = (self.right.offset_v + self.left.offset_v) / 2
        values = [h, v, self.yaw / 30, self.pitch / 30, self.roll / 30]
        if position:
            values += [self.face_x - 0.5, self.face_y - 0.5, self.face_scale * 5]
        return np.array(values, dtype=float)


def extract(face: FaceObservation | None, image_aspect: float = 9 / 16) -> GazeFeatures | None:
    """Features and the gate decision for one face observation (``None``: no face at all)."""
    estimate = estimate_gaze(face)
    if face is None or estimate is None:
        return None
    r, left = estimate.right, estimate.left
    cx = (r.center[0] + left.center[0]) / 2
    cy = (r.center[1] + left.center[1]) / 2
    # Distance between the eye centres in image widths (y converted from image heights).
    scale = math.hypot(r.center[0] - left.center[0], (r.center[1] - left.center[1]) * image_aspect)
    reason = Reason.OK
    if min(r.openness, left.openness) < MIN_OPENNESS:
        reason = Reason.CLOSED
    elif scale < MIN_FACE_SCALE:
        reason = Reason.TOO_SMALL
    elif abs(estimate.head_yaw_deg) > MAX_HEAD_YAW or abs(estimate.head_pitch_deg) > MAX_HEAD_PITCH:
        reason = Reason.HEAD_TURNED
    elif (
        abs(r.offset_h - left.offset_h) > MAX_EYE_DISAGREEMENT
        or abs(r.offset_v - left.offset_v) > MAX_EYE_DISAGREEMENT
    ):
        reason = Reason.DISAGREE
    return GazeFeatures(
        right=EyeFeatures(r.offset_h, r.offset_v, r.openness),
        left=EyeFeatures(left.offset_h, left.offset_v, left.openness),
        yaw=estimate.head_yaw_deg,
        pitch=estimate.head_pitch_deg,
        roll=estimate.head_roll_deg,
        face_x=cx,
        face_y=cy,
        face_scale=scale,
        valid=reason == Reason.OK,
        reason=reason,
        estimate=estimate,
        image_aspect=image_aspect,
    )


def to_dict(f: GazeFeatures) -> dict:
    """Plain numbers for a local diagnostic recording (no landmarks, no images)."""
    return {
        "r": [round(f.right.offset_h, 4), round(f.right.offset_v, 4), round(f.right.openness, 3)],
        "l": [round(f.left.offset_h, 4), round(f.left.offset_v, 4), round(f.left.openness, 3)],
        "pose": [round(f.yaw, 2), round(f.pitch, 2), round(f.roll, 2)],
        "face": [round(f.face_x, 4), round(f.face_y, 4), round(f.face_scale, 4)],
        "aspect": round(f.image_aspect, 4),
        "valid": f.valid,
        "reason": f.reason,
    }


def from_dict(d: dict) -> GazeFeatures:
    return GazeFeatures(
        right=EyeFeatures(*d["r"]),
        left=EyeFeatures(*d["l"]),
        yaw=d["pose"][0],
        pitch=d["pose"][1],
        roll=d["pose"][2],
        face_x=d["face"][0],
        face_y=d["face"][1],
        face_scale=d["face"][2],
        valid=bool(d["valid"]),
        reason=str(d["reason"]),
        image_aspect=float(d.get("aspect", 9 / 16)),
    )
