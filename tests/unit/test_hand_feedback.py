"""Brief 016A (M162): RGB hand visual feedback."""

from __future__ import annotations

import itertools
from dataclasses import replace

import pytest

from interactive_scrolling.actions.types import ActionRecord, ActionStatus, ActionType, ControlMode
from interactive_scrolling.config.settings import AppearanceSettings, ConfigError
from interactive_scrolling.gestures.types import GestureEvent, GestureType
from interactive_scrolling.vision.landmarks import Handedness
from interactive_scrolling.visualization.hand_feedback import DEFAULT_PALETTE, FADE_MS, HandFeedback

MS = 1_000_000
STATIC = "#123456"
_ids = itertools.count()


class Clock:
    def __init__(self) -> None:
        self.t = 10_000 * MS

    def __call__(self) -> int:
        return self.t

    def advance(self, ms: float) -> None:
        self.t += int(ms * MS)


def record(
    status: ActionStatus,
    hand: Handedness = Handedness.RIGHT,
    mode: ControlMode = ControlMode.LIVE_CONTROL,
    source: str = "local",
    action: ActionType = ActionType.NEXT_SHORT,
    record_id: str | None = None,
) -> ActionRecord:
    event = GestureEvent(GestureType.INDEX_SWIPE_UP, 0, 1, hand)
    return ActionRecord(
        record_id=record_id or f"r{next(_ids)}",
        event=event,
        action=action,
        mode=mode,
        status=status,
        source=source,
    )


def feedback(mode: str = "unified", reduced: bool = True) -> tuple[HandFeedback, Clock]:
    clock = Clock()
    return HandFeedback(mode, reduced_motion=lambda: reduced, clock_ns=clock), clock


def color(fb: HandFeedback, hand: Handedness = Handedness.RIGHT) -> str:
    return fb.color_for(hand, STATIC)


def test_only_confirmed_successful_actions_change_the_colour() -> None:
    fb, clock = feedback()
    start = color(fb)
    for status in (
        ActionStatus.QUEUED,
        ActionStatus.DISPATCHED,
        ActionStatus.REJECTED,
        ActionStatus.FAILED,
        ActionStatus.UNKNOWN,
        ActionStatus.NO_CHANGE,
        ActionStatus.NOT_EXECUTED,  # Live Control, no action mapped
    ):
        assert not fb.on_record(record(status))
        clock.advance(1000)
    assert color(fb) == start
    assert fb.on_record(record(ActionStatus.SUCCEEDED))
    assert color(fb) == DEFAULT_PALETTE[1] != start


def test_the_same_record_acknowledged_twice_changes_once() -> None:
    fb, clock = feedback()
    assert fb.on_record(record(ActionStatus.SUCCEEDED, record_id="x"))
    clock.advance(2000)
    assert not fb.on_record(record(ActionStatus.SUCCEEDED, record_id="x"))
    assert fb.changes == 1


def test_guest_and_unmapped_records_never_colour_this_hand() -> None:
    fb, _ = feedback()
    assert not fb.on_record(record(ActionStatus.SUCCEEDED, source="guest"))
    assert not fb.on_record(record(ActionStatus.SUCCEEDED, action=ActionType.NONE))
    assert fb.changes == 0


def test_visual_cooldown_drops_instead_of_queueing() -> None:
    fb, clock = feedback()
    assert fb.on_record(record(ActionStatus.SUCCEEDED))
    clock.advance(200)
    assert not fb.on_record(record(ActionStatus.SUCCEEDED))  # within 475 ms: dropped
    clock.advance(200)
    assert not fb.on_record(record(ActionStatus.SUCCEEDED))
    after_burst = color(fb)
    clock.advance(5000)
    # Nothing was queued: long after the burst the colour is still the first change.
    assert color(fb) == after_burst == DEFAULT_PALETTE[1]
    assert fb.dropped == 2 and fb.changes == 1
    clock.advance(1)
    assert fb.on_record(record(ActionStatus.SUCCEEDED))
    assert color(fb) == DEFAULT_PALETTE[2]


def test_cooldown_boundary_is_on_the_monotonic_clock() -> None:
    fb, clock = feedback()
    fb.on_record(record(ActionStatus.SUCCEEDED))
    clock.advance(474.9)
    assert not fb.on_record(record(ActionStatus.SUCCEEDED))
    clock.advance(0.1)
    assert fb.on_record(record(ActionStatus.SUCCEEDED))


def test_no_strobing_at_most_three_changes_per_second() -> None:
    fb, clock = feedback()
    changes = 0
    for _ in range(100):  # a success every 50 ms for 5 s
        changes += fb.on_record(record(ActionStatus.SUCCEEDED))
        clock.advance(50)
    assert changes / 5.0 <= 3.0 - 0.8  # about 2 per second


def test_gesture_test_is_distinguished_and_does_not_change_the_colour() -> None:
    fb, clock = feedback()
    start = color(fb)
    assert fb.on_record(record(ActionStatus.NOT_EXECUTED, mode=ControlMode.GESTURE_TEST))
    assert fb.test_active() and color(fb) == start
    clock.advance(500)
    assert not fb.test_active()


def test_split_mode_colours_each_hand_separately() -> None:
    fb, clock = feedback("split")
    left0, right0 = color(fb, Handedness.LEFT), color(fb, Handedness.RIGHT)
    assert left0 != right0
    fb.on_record(record(ActionStatus.SUCCEEDED, hand=Handedness.LEFT))
    assert color(fb, Handedness.LEFT) != left0
    assert color(fb, Handedness.RIGHT) == right0
    clock.advance(500)
    fb.on_record(record(ActionStatus.SUCCEEDED, hand=Handedness.RIGHT))
    assert color(fb, Handedness.RIGHT) != right0


def test_unified_mode_colours_both_hands_together() -> None:
    fb, _ = feedback("unified")
    fb.on_record(record(ActionStatus.SUCCEEDED, hand=Handedness.LEFT))
    assert color(fb, Handedness.LEFT) == color(fb, Handedness.RIGHT) == DEFAULT_PALETTE[1]


def test_static_mode_never_changes() -> None:
    fb, clock = feedback("static")
    for _ in range(5):
        fb.on_record(record(ActionStatus.SUCCEEDED))
        clock.advance(1000)
    assert color(fb) == STATIC and fb.changes == 0


def test_fade_unless_reduced_motion() -> None:
    fb, clock = feedback(reduced=False)
    fb.on_record(record(ActionStatus.SUCCEEDED))
    clock.advance(FADE_MS / 2)
    mid = color(fb)
    assert mid not in (DEFAULT_PALETTE[0], DEFAULT_PALETTE[1])
    clock.advance(FADE_MS)
    assert color(fb) == DEFAULT_PALETTE[1]
    instant, _ = feedback(reduced=True)
    instant.on_record(record(ActionStatus.SUCCEEDED))
    assert color(instant) == DEFAULT_PALETTE[1]


def test_custom_palette_and_settings_validation() -> None:
    fb, _ = feedback()
    a = replace(AppearanceSettings(), hand_palette="#000000, #FFFFFF", hand_color_mode="unified")
    fb.apply(a)
    assert color(fb) == "#000000"
    fb.on_record(record(ActionStatus.SUCCEEDED))
    assert color(fb) == "#ffffff"
    for bad in (
        {"hand_palette": "#ff0000"},
        {"hand_palette": "red, blue"},
        {"hand_color_mode": "rainbow"},
        {"hand_color_cooldown_ms": 100},
        {"hand_color_cooldown_ms": True},
    ):
        with pytest.raises(ConfigError):
            replace(AppearanceSettings(), **bad)


def test_feedback_settings_round_trip_through_the_store(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from interactive_scrolling.storage.settings_store import section_from_json, section_to_json

    a = replace(
        AppearanceSettings(),
        hand_color_mode="split",
        hand_palette="#010203,#040506",
        hand_color_cooldown_ms=600,
    )
    warnings: list[str] = []
    assert section_from_json(AppearanceSettings, section_to_json(a), "a", warnings) == a
    assert warnings == []


def _paint(renderer, hand_obs):  # type: ignore[no-untyped-def]
    from PySide6.QtGui import QImage, QPainter

    from interactive_scrolling.config.settings import OverlaySettings
    from interactive_scrolling.vision.landmarks import TrackingResult
    from interactive_scrolling.visualization.geometry import ViewTransform

    image = QImage(640, 480, QImage.Format.Format_ARGB32)
    image.fill(0)
    tracking = TrackingResult(0, 1, 640, 480, (hand_obs,))
    painter = QPainter(image)
    renderer.paint(
        painter, ViewTransform.fit(640, 480, 640, 480), tracking, None, OverlaySettings()
    )
    painter.end()
    return image


def _has_color(image, hex_color: str) -> bool:  # type: ignore[no-untyped-def]
    from PySide6.QtGui import QColor

    want = QColor(hex_color)
    for y in range(0, image.height(), 2):
        for x in range(0, image.width(), 2):
            c = image.pixelColor(x, y)
            if c.alpha() == 255 and (c.red(), c.green(), c.blue()) == (
                want.red(),
                want.green(),
                want.blue(),
            ):
                return True
    return False


def test_the_overlay_draws_the_feedback_colour(qapp) -> None:  # type: ignore[no-untyped-def]
    from interactive_scrolling.research.synthetic_hand import POINTING, make_observation
    from interactive_scrolling.visualization.overlay import OverlayRenderer

    renderer = OverlayRenderer()
    fb, _ = feedback()
    renderer.feedback = fb
    hand = make_observation(POINTING, (320, 260), 95.0)
    assert _has_color(_paint(renderer, hand), DEFAULT_PALETTE[0])
    fb.on_record(record(ActionStatus.SUCCEEDED, hand=hand.handedness))
    image = _paint(renderer, hand)
    assert _has_color(image, DEFAULT_PALETTE[1])
    assert not _has_color(image, DEFAULT_PALETTE[0])


def test_a_previously_chosen_skeleton_colour_is_kept_as_static(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import json

    from interactive_scrolling.storage.settings_store import SettingsStore, UserSettings

    path = tmp_path / "settings.json"
    assert SettingsStore(path).save(UserSettings())
    raw = json.loads(path.read_text(encoding="utf-8"))
    del raw["appearance"]["hand_color_mode"]
    raw["appearance"]["skeleton_color"] = "#ff8800"
    path.write_text(json.dumps(raw), encoding="utf-8")
    store = SettingsStore(path)
    loaded = store.load()
    assert loaded.appearance.hand_color_mode == "static"
    assert loaded.appearance.skeleton_color == "#ff8800"
    assert any("skeleton colour is kept" in m for m in store.migrations)
    # Users who never chose a colour get the new default.
    raw["appearance"]["skeleton_color"] = "auto"
    path.write_text(json.dumps(raw), encoding="utf-8")
    assert SettingsStore(path).load().appearance.hand_color_mode == "unified"
