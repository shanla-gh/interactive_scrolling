"""An articulated synthetic hand for tests and controlled research trajectories.

The hand is built in 3D (pixel units, x right, y down, z away from the camera) from finger
flexion angles, rotated in the image plane, and projected orthographically to normalized
landmarks (z scaled like x), which is how MediaPipe reports them. Moved from
``tests/gesture_helpers.py`` in Brief 016A so the research trajectory generator
(``research.trajectories``) and the tests share one hand model.

Synthetic hands are engineering fixtures: results on them are never evidence of how real hands
are recognized.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from interactive_scrolling.vision.landmarks import Handedness, HandObservation

W, H = 1280, 720
FPS = 30.0

# Palm geometry in palm-length units (wrist at origin, fingers pointing up = -y).
_MCP = {
    "index": (-0.30, -1.0),
    "middle": (0.0, -1.0),
    "ring": (0.28, -0.95),
    "pinky": (0.52, -0.85),
}
_SEGMENTS = {
    "index": (0.40, 0.25, 0.22),
    "middle": (0.45, 0.27, 0.25),
    "ring": (0.40, 0.25, 0.22),
    "pinky": (0.30, 0.20, 0.18),
}
_THUMB_CMC = (-0.35, -0.20)
_THUMB_SEGMENTS = (0.32, 0.27, 0.25)
_ORDER = ("index", "middle", "ring", "pinky")

EXTENDED = (5.0, 5.0, 5.0)
CURLED = (80.0, 100.0, 60.0)


@dataclass(frozen=True)
class Pose:
    fingers: dict[str, tuple[float, float, float]]
    thumb_dir: tuple[float, float, float]
    thumb_bend: tuple[float, float]
    roll_deg: float = 0.0
    index_in_plane: bool = False
    """Curl the index finger sideways in the image plane (towards +x before roll and mirroring)
    instead of towards the camera, as in the half-heart."""


def _unit(v: np.ndarray) -> np.ndarray:
    return v / np.linalg.norm(v)


OPEN = Pose({f: EXTENDED for f in _ORDER}, (-0.6, -0.8, 0.0), (5.0, 5.0))
POINTING = Pose(
    {"index": EXTENDED, "middle": CURLED, "ring": CURLED, "pinky": CURLED},
    (0.6, -0.5, -0.6),
    (45.0, 50.0),
)
FIST = Pose({f: CURLED for f in _ORDER}, (0.6, -0.5, -0.6), (45.0, 50.0))
# Thumb extended sideways, then the whole hand is rolled so the thumb points up.
THUMBS_UP = Pose({f: CURLED for f in _ORDER}, (-1.0, 0.0, 0.0), (5.0, 5.0), roll_deg=90.0)
THUMBS_DOWN = Pose({f: CURLED for f in _ORDER}, (-1.0, 0.0, 0.0), (5.0, 5.0), roll_deg=-90.0)
# One half of a two-handed heart: hand upright, index curving over sideways with its tip hooking
# down, thumb pointing down towards the heart's bottom point, the other fingers folded.
HALF_HEART = Pose(
    {"index": (40.0, 70.0, 50.0), "middle": CURLED, "ring": CURLED, "pinky": CURLED},
    (0.55, 0.83, 0.0),
    (5.0, 5.0),
    index_in_plane=True,
)
# The same hand with the fingertips touching (a pinch) and a horizontal "C" (hand on its side).
PINCH = Pose(
    {"index": (40.0, 70.0, 50.0), "middle": CURLED, "ring": CURLED, "pinky": CURLED},
    (0.2, -0.98, 0.0),
    (5.0, 5.0),
    index_in_plane=True,
)
C_SIDEWAYS = Pose(HALF_HEART.fingers, HALF_HEART.thumb_dir, HALF_HEART.thumb_bend, 90.0, True)


def index_curl(fraction: float) -> Pose:
    """POINTING with the index finger curled by ``fraction`` of a fist curl (a finger flick)."""
    index = tuple(a * fraction for a in CURLED)
    return Pose({**POINTING.fingers, "index": index}, POINTING.thumb_dir, POINTING.thumb_bend)


def _chain(
    base: np.ndarray, direction: np.ndarray, lengths, bends, toward: np.ndarray | None = None
) -> list[np.ndarray]:
    """Joint positions along a finger; bends curl the finger towards ``toward`` (default: the
    camera, -z)."""
    toward = np.array([0.0, 0.0, -1.0]) if toward is None else toward
    points = []
    angle = 0.0
    position = base
    for length, bend in zip(lengths, bends, strict=True):
        angle += math.radians(bend)
        step = math.cos(angle) * direction + math.sin(angle) * toward
        position = position + length * _unit(step)
        points.append(position)
    return points


def hand_landmarks(pose: Pose, scale: float = 1.0) -> np.ndarray:
    """21 landmarks in palm-length units, wrist at the origin, before placement."""
    pts = np.zeros((21, 3))
    cmc = np.array([*_THUMB_CMC, 0.0])
    pts[1] = cmc
    thumb_dir = _unit(np.array(pose.thumb_dir))
    thumb = _chain(cmc, thumb_dir, _THUMB_SEGMENTS, (0.0, *pose.thumb_bend))
    pts[2:5] = thumb
    for i, name in enumerate(_ORDER):
        mcp = np.array([*_MCP[name], 0.0])
        base = 5 + 4 * i
        pts[base] = mcp
        direction = _unit(mcp)
        toward = None
        if name == "index" and pose.index_in_plane:
            toward = np.array([-direction[1], direction[0], 0.0])
        pts[base + 1 : base + 4] = _chain(
            mcp, direction, _SEGMENTS[name], pose.fingers[name], toward
        )
    roll = math.radians(pose.roll_deg)
    rot = np.array(
        [[math.cos(roll), -math.sin(roll), 0], [math.sin(roll), math.cos(roll), 0], [0, 0, 1]]
    )
    return pts @ rot.T * scale


def make_observation(
    pose: Pose,
    wrist_px: tuple[float, float],
    palm_px: float = 100.0,
    handedness: Handedness = Handedness.RIGHT,
    score: float | None = 0.95,
    mirror: bool = False,
) -> HandObservation:
    pts = hand_landmarks(pose, palm_px)
    if mirror:  # a left hand is the mirror image of a right hand
        pts[:, 0] = -pts[:, 0]
    pts[:, 0] += wrist_px[0]
    pts[:, 1] += wrist_px[1]
    landmarks = np.empty((21, 3), dtype=np.float32)
    landmarks[:, 0] = pts[:, 0] / W
    landmarks[:, 1] = pts[:, 1] / H
    landmarks[:, 2] = pts[:, 2] / W
    return HandObservation(landmarks=landmarks, handedness=handedness, handedness_score=score)
