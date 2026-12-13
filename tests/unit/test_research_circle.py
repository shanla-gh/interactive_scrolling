"""Brief 016A (M159): circular-gesture research candidate (not connected to Live Control)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from interactive_scrolling.research.circle import (
    CircleParams,
    CircleRecognizer,
    circle_path,
    circularity,
)
from interactive_scrolling.research.lab import run_frames
from interactive_scrolling.research.synthetic_hand import POINTING, H, W, make_observation

FPS = 30.0


def frames(position, seconds: float):  # type: ignore[no-untyped-def]
    return [
        (
            1_000_000_000 + int(i / FPS * 1e9),
            (make_observation(POINTING, position(i / FPS), 95.0),),
            W,
            H,
        )
        for i in range(int(seconds * FPS))
    ]


@pytest.mark.parametrize("clockwise", [True, False])
@pytest.mark.parametrize("aspect", [1.0, 1.6])
def test_one_event_per_revolution_with_the_right_rotation(clockwise: bool, aspect: float) -> None:
    path = circle_path((640, 400), (110, 110 / aspect), 1.0, 2.0, clockwise)
    events = run_frames(CircleRecognizer(), frames(path, 3.4))
    want = "circle_cw" if clockwise else "circle_ccw"
    assert [e.gesture for e in events] == [want, want]


def test_partial_circles_are_not_circles() -> None:
    for turns in (1 / 3, 0.5, 0.75):
        path = circle_path((640, 400), (110, 110), 1.0, turns, True)
        assert run_frames(CircleRecognizer(), frames(path, 2.5)) == []


def test_circularity_separates_round_paths_from_thin_loops() -> None:
    a = np.linspace(0, 2 * math.pi, 200, endpoint=False)
    assert circularity(np.c_[np.cos(a), np.sin(a)]) == pytest.approx(1.0, abs=0.01)
    assert circularity(np.c_[2 * np.cos(a), np.sin(a)]) == pytest.approx(0.84, abs=0.02)
    assert circularity(np.c_[np.cos(a), 0.1 * np.sin(a)]) < 0.3


def test_a_tracking_gap_breaks_the_trajectory() -> None:
    path = circle_path((640, 400), (110, 110), 1.2, 1.0, True)
    clip = frames(path, 2.4)
    gap = [(t, () if 25 <= i <= 40 else hands, w, h) for i, (t, hands, w, h) in enumerate(clip)]
    assert run_frames(CircleRecognizer(CircleParams()), gap) == []
