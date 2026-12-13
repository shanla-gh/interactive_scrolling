"""Synthetic hands with articulated fingers and scripted motion for gesture tests.

The hand is built in 3D (pixel units, x right, y down, z away from the camera) from finger
flexion angles, rotated in the image plane, and projected orthographically to normalized
landmarks (z scaled like x), which is how MediaPipe reports them. Motion patterns in the tests
mirror the behaviour observed in labeled recordings of real gestures (see
docs/architecture/GESTURES.md): strokes with fast returns, curled wind-ups before sweeps,
hands raised into view while already pointing, poses held between movements.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from interactive_scrolling.config.settings import GestureSettings
from interactive_scrolling.gestures.engine import GestureEngine
from interactive_scrolling.gestures.types import GestureEvent, GestureFrame
from interactive_scrolling.motion.analyzer import MotionAnalyzer
from interactive_scrolling.research.synthetic_hand import (  # noqa: F401 - re-exported
    C_SIDEWAYS,
    CURLED,
    EXTENDED,
    FIST,
    FPS,
    HALF_HEART,
    OPEN,
    PINCH,
    POINTING,
    THUMBS_DOWN,
    THUMBS_UP,
    H,
    Pose,
    W,
    hand_landmarks,
    index_curl,
    make_observation,
)
from interactive_scrolling.vision.landmarks import Handedness, TrackingResult


@dataclass
class Hand:
    """A scripted hand: position, pose and identity as functions of time (seconds)."""

    position: Callable[[float], tuple[float, float] | None]
    pose: Callable[[float], Pose] = lambda t: POINTING
    handedness: Handedness = Handedness.RIGHT
    label: Callable[[float], Handedness] | None = None
    """Optional per-frame handedness label (to simulate MediaPipe label flips)."""
    score: float | None = 0.95
    palm_px: float = 100.0


def still(x: float, y: float) -> Callable[[float], tuple[float, float]]:
    return lambda t: (x, y)


def stroke(
    start: tuple[float, float],
    end: tuple[float, float],
    t_start: float,
    duration: float,
    then: Callable[[float], tuple[float, float] | None] | None = None,
) -> Callable[[float], tuple[float, float] | None]:
    """Hold ``start`` until ``t_start``, move to ``end`` with a smooth (cosine) velocity profile
    over ``duration``, then follow ``then`` (or hold ``end``)."""

    def position(t: float) -> tuple[float, float] | None:
        if t < t_start:
            return start
        if t <= t_start + duration:
            u = (t - t_start) / duration
            s = (1 - math.cos(math.pi * u)) / 2
            return (start[0] + (end[0] - start[0]) * s, start[1] + (end[1] - start[1]) * s)
        return then(t) if then is not None else end

    return position


def chain(*segments: tuple[float, Callable[[float], tuple[float, float] | None]]):
    """Piecewise path: list of (t_begin, path) in increasing t_begin order."""

    def position(t: float) -> tuple[float, float] | None:
        current = segments[0][1]
        for begin, path in segments:
            if t >= begin:
                current = path
        return current(t)

    return position


def run(
    hands: Iterable[Hand],
    seconds: float,
    settings: GestureSettings | None = None,
    fps: float = FPS,
    engine: GestureEngine | None = None,
) -> tuple[list[GestureEvent], list[GestureFrame]]:
    """Feed the scripted hands through the motion analyzer and gesture engine."""
    hands = list(hands)
    analyzer = MotionAnalyzer()
    engine = engine or GestureEngine(settings or GestureSettings())
    events: list[GestureEvent] = []
    frames: list[GestureFrame] = []
    n = int(seconds * fps)
    for i in range(n):
        t = i / fps
        observations = []
        for hand in hands:
            position = hand.position(t)
            if position is None:
                continue
            observations.append(
                make_observation(
                    hand.pose(t),
                    position,
                    hand.palm_px,
                    hand.label(t) if hand.label is not None else hand.handedness,
                    hand.score,
                    mirror=hand.handedness is Handedness.LEFT,
                )
            )
        tracking = TrackingResult(i, int(1_000_000_000 + t * 1e9), W, H, tuple(observations))
        frame = engine.update(tracking, analyzer.update(tracking))
        frames.append(frame)
        events.extend(frame.events)
    return events, frames


def kinds(events: Iterable[GestureEvent]) -> list[str]:
    return [e.gesture.name for e in events]


def rejections(frames: Iterable[GestureFrame]) -> list[str]:
    return [f.rejection.reason for f in frames if f.rejection is not None]
