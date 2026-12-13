"""Brief 016A (M160): Double Fist research candidate (not in production)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from interactive_scrolling.research.hand_state import ACTIONS, DoubleFistRecognizer, HandStateParams
from interactive_scrolling.research.lab import run_frames
from interactive_scrolling.research.synthetic_hand import POINTING, make_observation
from interactive_scrolling.vision.landmarks import Handedness

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from hand_state_lab_016 import clip


@pytest.mark.parametrize("hand", [Handedness.RIGHT, Handedness.LEFT])
def test_double_fist_maps_each_anatomical_hand_to_its_action(hand: Handedness) -> None:
    events = run_frames(DoubleFistRecognizer(), clip(hand, 0.2))
    assert [e.gesture for e in events] == [f"double_fist_{hand.value.lower()}"]
    assert events[0].reason == ACTIONS[hand]
    assert ACTIONS == {Handedness.RIGHT: "speed_toggle", Handedness.LEFT: "auto_scroll_toggle"}


def test_single_slow_and_moving_fists_are_not_double_fists() -> None:
    for frames in (
        clip(Handedness.RIGHT, 0.2, fists=1),
        clip(Handedness.RIGHT, 0.8),
        clip(Handedness.RIGHT, 0.2, move_px_s=600.0),
    ):
        assert run_frames(DoubleFistRecognizer(), frames) == []


def test_occasional_wrong_labels_do_not_change_the_hand() -> None:
    events = run_frames(DoubleFistRecognizer(), clip(Handedness.LEFT, 0.2, flip_share=0.1))
    assert [e.gesture for e in events] == ["double_fist_left"]


def test_an_unclear_hand_is_withheld_not_guessed() -> None:
    recognizer = DoubleFistRecognizer()
    assert run_frames(recognizer, clip(Handedness.LEFT, 0.2, flip_share=0.5, seed=11)) == []
    assert recognizer.withheld == 1


def test_the_release_must_be_an_open_hand() -> None:
    """v1 accepted any non-fist release and fired on pointing swipes (28 false double fists in
    19.6 min of development recordings; v2: 0)."""
    # clip(): open 1.0 s (frames 0-29), fist 0.25 s (30-37), release 0.2 s (38-43), fist...
    release = range(38, 44)
    swapped = [
        (t, (make_observation(POINTING, (500.0, 420.0), 110.0),) if i in release else hands, w, h)
        for i, (t, hands, w, h) in enumerate(clip(Handedness.RIGHT, 0.2))
    ]
    assert run_frames(DoubleFistRecognizer(), swapped) == []
    v1 = DoubleFistRecognizer(HandStateParams(open_release=False))
    assert [e.gesture for e in run_frames(v1, swapped)] == ["double_fist_right"]
