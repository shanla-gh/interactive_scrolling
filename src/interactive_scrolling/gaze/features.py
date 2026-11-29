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

Brief 012 (Gaze Engine 2.0) adds per-eye *details* (``EyeDetail``), because the Director's
recordings showed that the lid-relative vertical offset carries almost no vertical gaze
signal (the eyelids follow the eye up and down):

* the iris position across the eye relative to the eye-corner line (the corners are fixed to
  the skull, the lids are not);
* the lid aperture measured from three lid landmark pairs (the blink score saturates);
* the iris radius in eye widths;
* the face model's own eye-direction blendshapes (look up / down / in / out).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from interactive_scrolling.vision.face_tracker import FaceObservation
from interactive_scrolling.wellbeing.gaze import (
    L_INNER,
    L_IRIS,
    L_OUTER,
    R_INNER,
    R_IRIS,
    R_OUTER,
    GazeEstimate,
    estimate_gaze,
)

# Lid landmark pairs (upper, lower) per eye, from the outer to the inner side of the pupil.
R_LIDS = ((160, 144), (159, 145), (158, 153))
L_LIDS = ((387, 373), (386, 374), (385, 380))
R_RING = (469, 470, 471, 472)
L_RING = (474, 475, 476, 477)

MIN_OPENNESS = 0.45
"""Below this (1 - blink score) for either eye the observation is a blink or closed eye."""
MIN_FACE_SCALE = 0.05
"""Distance between the eye centres below this share of the image width: too far away."""
MAX_HEAD_YAW = 35.0
MAX_HEAD_PITCH = 30.0
MAX_EYE_DISAGREEMENT = 0.25
"""Eye widths. A gap beyond this means a gross landmark error. Brief 011 chose 0.18 on
synthetic data (0.10 rejected 44 % of ordinary synthetic samples). Brief 013: in the Director's
first recording in the app's camera format (1280 x 720) the two eyes' horizontal offsets
differed by 0.15 at the median (p95 0.175) while looking at a dot - a constant per-person
offset the per-eye model absorbs - so 0.18 rejected 21 % of the observations inside the Short;
0.25 recovered all of them with an unchanged error (112 -> 113 px), and the calibrated-range
check still catches implausible single-eye values."""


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
class EyeDetail:
    """Brief 012 eye details (in eye widths, except the blendshape scores)."""

    corner_v: float
    """Iris centre across the eye-corner line; positive downwards in the image."""
    aperture: float
    """Mean distance between three upper / lower lid landmark pairs."""
    iris_radius: float
    look_h: float
    """Face-model blendshapes: towards the person's left minus towards their right."""
    look_v: float
    """Face-model blendshapes: look down minus look up (NaN when the model gave none)."""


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
    right_detail: EyeDetail | None = None
    left_detail: EyeDetail | None = None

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


def _detail(
    lm: np.ndarray,
    corners: tuple[int, int, int],
    lids: tuple[tuple[int, int], ...],
    ring: tuple[int, ...],
    image_aspect: float,
    look: tuple[float, float],
) -> EyeDetail | None:
    """Eye details in an isotropic image frame (y converted from image heights to widths)."""
    if lm.shape[0] <= max(ring):
        return None
    outer, inner, iris = corners
    pt = lm[:, :2].astype(float) * np.array([1.0, image_aspect])
    a, b = pt[outer], pt[inner]
    width = float(np.linalg.norm(b - a))
    if width < 1e-6:
        return None
    unit = (b - a) / width
    normal = np.array([-unit[1], unit[0]])
    if normal[1] < 0:
        normal = -normal
    centre = pt[iris]
    corner_v = float(np.dot(centre - (a + b) / 2, normal)) / width
    aperture = float(np.mean([np.dot(pt[lo] - pt[up], normal) for up, lo in lids])) / width
    radius = float(np.mean([np.linalg.norm(pt[i] - centre) for i in ring])) / width
    return EyeDetail(corner_v, aperture, radius, look[0], look[1])


def _details(
    face: FaceObservation, image_aspect: float
) -> tuple[EyeDetail | None, EyeDetail | None]:
    shapes = face.blendshapes
    if "eyeLookDownRight" in shapes:

        def g(name: str) -> float:
            return float(shapes.get(name, 0.0))

        look_r = (
            g("eyeLookInRight") - g("eyeLookOutRight"),
            g("eyeLookDownRight") - g("eyeLookUpRight"),
        )
        look_l = (
            g("eyeLookOutLeft") - g("eyeLookInLeft"),
            g("eyeLookDownLeft") - g("eyeLookUpLeft"),
        )
    else:
        look_r = look_l = (math.nan, math.nan)
    lm = face.landmarks
    right = _detail(lm, (R_OUTER, R_INNER, R_IRIS), R_LIDS, R_RING, image_aspect, look_r)
    left = _detail(lm, (L_OUTER, L_INNER, L_IRIS), L_LIDS, L_RING, image_aspect, look_l)
    return right, left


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
    right_detail, left_detail = _details(face, image_aspect)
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
        right_detail=right_detail,
        left_detail=left_detail,
    )


def _round(value: float, digits: int = 4) -> float | None:
    return None if math.isnan(value) else round(value, digits)


def _detail_list(d: EyeDetail) -> list:
    return [
        _round(d.corner_v),
        _round(d.aperture),
        _round(d.iris_radius),
        _round(d.look_h),
        _round(d.look_v),
    ]


def _detail_from(values: list | None) -> EyeDetail | None:
    if not values:
        return None
    return EyeDetail(*[math.nan if v is None else float(v) for v in values])


def to_dict(f: GazeFeatures) -> dict:
    """Plain numbers for a local diagnostic recording (no landmarks, no images)."""
    out = {
        "r": [round(f.right.offset_h, 4), round(f.right.offset_v, 4), round(f.right.openness, 3)],
        "l": [round(f.left.offset_h, 4), round(f.left.offset_v, 4), round(f.left.openness, 3)],
        "pose": [round(f.yaw, 2), round(f.pitch, 2), round(f.roll, 2)],
        "face": [round(f.face_x, 4), round(f.face_y, 4), round(f.face_scale, 4)],
        "aspect": round(f.image_aspect, 4),
        "valid": f.valid,
        "reason": f.reason,
    }
    if f.right_detail is not None and f.left_detail is not None:
        out["rd"] = _detail_list(f.right_detail)
        out["ld"] = _detail_list(f.left_detail)
    return out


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
        right_detail=_detail_from(d.get("rd")),
        left_detail=_detail_from(d.get("ld")),
    )
