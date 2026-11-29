"""Physically based synthetic gaze observations (Brief 011 development benchmark).

No person is involved. MediaPipe's canonical face mesh (centimetres) is placed in front of a
pinhole webcam mounted above a modelled screen. Each eye is a sphere behind its eye corners;
the iris centre sits on the sphere in the direction of a known screen target (with a
per-subject offset between the optical and the visual axis, "kappa"). The eyelid midpoint
follows the iris partly, as real lids do. Landmarks and head angles get Gaussian noise of a
chosen size. The resulting ``FaceObservation`` goes through the *real* feature extraction
(``wellbeing/gaze.py``), calibration and estimation code.

What this can show: whether the coordinate mathematics are right, how candidate estimators
behave under head movement, distance changes, camera placement, noise and eye closure, and
what filters do to jitter and latency. What it cannot show: real human accuracy (real
landmark errors, eyelid shapes, glasses, lighting and behaviour differ). Results from it are
always labelled synthetic.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from canonical_face import canonical_vertices
from interactive_scrolling.vision.face_tracker import FaceObservation

R_EYE_CORNERS = (33, 133)
L_EYE_CORNERS = (263, 362)
R_IRIS_IDX = range(468, 473)
L_IRIS_IDX = range(473, 478)
R_LIDS = (159, 145)
L_LIDS = (386, 374)
_VERTICES: np.ndarray | None = None


def _mesh() -> np.ndarray:
    global _VERTICES
    if _VERTICES is None:
        _VERTICES = canonical_vertices()
    return _VERTICES


@dataclass(frozen=True)
class Setup:
    """Screen and camera geometry (centimetres; world: x = camera image right, y down, z away
    from the camera towards the user)."""

    screen_w_cm: float = 34.5
    screen_h_cm: float = 19.4
    screen_w_px: int = 1920
    screen_h_px: int = 1080
    camera_x_cm: float = 0.0
    """Camera position relative to the screen's horizontal centre, seen by the user (+ = the
    user's right)."""
    camera_above_cm: float = 1.0
    """Camera height above the screen's top edge."""
    image_w: int = 1280
    image_h: int = 720
    hfov_deg: float = 70.0

    @property
    def focal_px(self) -> float:
        return (self.image_w / 2) / math.tan(math.radians(self.hfov_deg / 2))

    def screen_to_world(self, sx_px: float, sy_px: float) -> np.ndarray:
        """A screen pixel (user's view, x right, y down) as a world point (z = 0)."""
        x_user = (sx_px / self.screen_w_px - 0.5) * self.screen_w_cm - self.camera_x_cm
        y = self.camera_above_cm + sy_px / self.screen_h_px * self.screen_h_cm
        return np.array([-x_user, y, 0.0])  # the camera faces the user: x flips


@dataclass(frozen=True)
class Subject:
    eyeball_radius_cm: float = 1.15
    eye_depth_cm: float = 1.25
    """Eyeball centre behind the eye-corner midpoint."""
    kappa_yaw_deg: float = 5.0
    """Visual axis offset from the optical axis (towards the nose, per eye, sign handled)."""
    kappa_pitch_deg: float = 1.5
    lid_follow: float = 0.4
    """Fraction of the iris's vertical movement the eyelid midpoint follows."""


@dataclass(frozen=True)
class Noise:
    landmark_px: float = 0.6
    """Standard deviation of eye-corner and lid landmarks, pixels at 640 px width."""
    iris_px: float = 0.8
    head_deg: float = 1.5
    seed: int = 0


@dataclass
class Pose:
    head_x_cm: float = 0.0
    head_y_cm: float = 12.0
    """Below the camera (positive y is down)."""
    distance_cm: float = 55.0
    yaw_deg: float = 0.0
    """Positive: the person turns to their left (as ``FaceObservation.yaw_deg``)."""
    pitch_deg: float = 0.0
    """Positive: looking up."""
    openness: float = 1.0


def _rotation(yaw_deg: float, pitch_deg: float) -> np.ndarray:
    """Head rotation in world coordinates for a face that faces the camera at zero.

    The face's forward direction (towards the camera) is -z. Yaw to the person's left turns it
    towards the person's left, which is +x in the camera image; pitch up turns it towards -y.
    """
    y, p = math.radians(yaw_deg), math.radians(pitch_deg)
    ry = np.array([[math.cos(y), 0, -math.sin(y)], [0, 1, 0], [math.sin(y), 0, math.cos(y)]])
    rx = np.array([[1, 0, 0], [0, math.cos(p), math.sin(p)], [0, -math.sin(p), math.cos(p)]])
    return ry @ rx


@dataclass
class Simulator:
    setup: Setup = field(default_factory=Setup)
    subject: Subject = field(default_factory=Subject)
    noise: Noise = field(default_factory=Noise)

    def __post_init__(self) -> None:
        self.rng = np.random.default_rng(self.noise.seed)

    def _world(self, mesh_points: np.ndarray, pose: Pose) -> np.ndarray:
        # Mesh: x right in the image, y up, z towards the viewer (camera).
        local = np.stack([mesh_points[:, 0], -mesh_points[:, 1], -mesh_points[:, 2]], axis=1)
        rot = _rotation(pose.yaw_deg, pose.pitch_deg)
        centre = np.array([pose.head_x_cm, pose.head_y_cm, pose.distance_cm])
        return local @ rot.T + centre

    def _project(self, world: np.ndarray) -> np.ndarray:
        s = self.setup
        f = s.focal_px
        u = (f * world[:, 0] / world[:, 2] + s.image_w / 2) / s.image_w
        v = (f * world[:, 1] / world[:, 2] + s.image_h / 2) / s.image_h
        return np.stack([u, v], axis=1)

    def observe(self, target_px: tuple[float, float] | None, pose: Pose) -> FaceObservation:
        """One noisy face observation while looking at ``target_px`` (screen pixels), or at
        nothing in particular (straight ahead) when ``None``."""
        mesh = _mesh()
        world = self._world(mesh, pose)
        rot = _rotation(pose.yaw_deg, pose.pitch_deg)
        target = (
            self.setup.screen_to_world(*target_px)
            if target_px is not None
            else world[[33, 263]].mean(axis=0) + rot @ np.array([0, 0, -50.0])
        )
        pts = np.zeros((478, 2))
        pts[:468] = self._project(world)
        z = np.zeros(478)
        z[:468] = world[:, 2]
        back = rot @ np.array([0.0, 0.0, self.subject.eye_depth_cm])
        for corners, iris_idx, lids, side in (
            (R_EYE_CORNERS, R_IRIS_IDX, R_LIDS, -1.0),
            (L_EYE_CORNERS, L_IRIS_IDX, L_LIDS, 1.0),
        ):
            centre = world[list(corners)].mean(axis=0) + back
            direction = target - centre
            direction /= np.linalg.norm(direction)
            # Kappa: the optical axis (where the iris sits) differs from the visual axis.
            kappa = _rotation(side * self.subject.kappa_yaw_deg, self.subject.kappa_pitch_deg)
            optical = kappa @ direction
            iris = centre + self.subject.eyeball_radius_cm * optical
            iris_2d = self._project(iris[None, :])[0]
            rest = centre + self.subject.eyeball_radius_cm * (rot @ np.array([0.0, 0.0, -1.0]))
            rest_2d = self._project(rest[None, :])[0]
            dy = iris_2d[1] - rest_2d[1]
            for lid in lids:
                pts[lid, 1] += self.subject.lid_follow * dy
            if pose.openness < 1.0:
                # A half-closed eye: the upper lid comes down over the iris.
                upper, lower = lids
                pts[upper, 1] += (1 - pose.openness) * (pts[lower, 1] - pts[upper, 1]) * 0.6
            for index in iris_idx:
                pts[index] = iris_2d
                z[index] = iris[2]
        scale = 640.0 / self.setup.image_w
        n = self.noise
        pts[:468] += self.rng.normal(0, n.landmark_px / 640 / scale * scale, pts[:468].shape) * (
            [1.0, self.setup.image_w / self.setup.image_h]
        )
        iris_noise = self.rng.normal(0, n.iris_px / 640, (2, 2))
        pts[468:473] += iris_noise[0] * [1.0, self.setup.image_w / self.setup.image_h]
        pts[473:478] += iris_noise[1] * [1.0, self.setup.image_w / self.setup.image_h]
        landmarks = np.zeros((478, 3), dtype=np.float32)
        landmarks[:, :2] = pts
        landmarks[:, 2] = (z - pose.distance_cm) / 100.0
        blink = 1.0 - pose.openness
        return FaceObservation(
            landmarks=landmarks,
            blendshapes={"eyeBlinkLeft": blink, "eyeBlinkRight": blink},
            yaw_deg=pose.yaw_deg + float(self.rng.normal(0, n.head_deg)),
            pitch_deg=pose.pitch_deg + float(self.rng.normal(0, n.head_deg)),
        )

    def with_subject(self, **changes: float) -> Simulator:
        return Simulator(self.setup, replace(self.subject, **changes), self.noise)
