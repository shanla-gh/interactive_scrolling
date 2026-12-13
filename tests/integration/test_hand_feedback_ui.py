"""Brief 016A (M162): RGB hand feedback in the application (Unified Settings, records)."""

from __future__ import annotations

from interactive_scrolling.actions.types import ActionStatus, ControlMode
from interactive_scrolling.config.settings import DEFAULT_HAND_PALETTE
from interactive_scrolling.vision.landmarks import Handedness
from tests.integration.test_normal_mode_ui import make_window
from tests.unit.test_hand_feedback import record


def test_both_views_share_one_feedback_state(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    assert window.video.renderer.feedback is window.hand_feedback
    assert window.creator.renderer.feedback is window.hand_feedback
    assert window.hand_feedback.mode == "unified"  # the approved default


def test_a_confirmed_action_changes_the_colour_and_a_test_does_not(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    fb = window.hand_feedback
    before = fb.color_for(Handedness.RIGHT, "#000000")
    window._on_record(record(ActionStatus.NOT_EXECUTED, mode=ControlMode.GESTURE_TEST))
    assert fb.color_for(Handedness.RIGHT, "#000000") == before and fb.test_active()
    fb._last_change_ns = None  # past the visual cooldown
    window._on_record(record(ActionStatus.SUCCEEDED))
    assert fb.changes == 1


def test_settings_live_in_unified_settings_and_apply(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    window.open_settings()
    settings = window.settings_window
    settings.open_page("effects")
    assert settings.hand_mode.currentData() == "unified"
    settings.hand_mode.setCurrentIndex(settings.hand_mode.findData("split"))
    settings.hand_mode.activated.emit(settings.hand_mode.currentIndex())
    assert window.services.user_settings.appearance.hand_color_mode == "split"
    assert window.hand_feedback.mode == "split"
    settings.hand_palette.setText("#ff0000, nonsense")
    settings.hand_palette.editingFinished.emit()
    assert "not a #rrggbb" in settings.hand_error.text()
    assert window.services.user_settings.appearance.hand_palette == DEFAULT_HAND_PALETTE
    settings.hand_palette.setText("#ff0000, #0000ff")
    settings.hand_palette.editingFinished.emit()
    assert window.hand_feedback.palette == ("#ff0000", "#0000ff")
    settings.hand_mode.setCurrentIndex(settings.hand_mode.findData("static"))
    settings.hand_mode.activated.emit(settings.hand_mode.currentIndex())
    assert not settings.hand_palette.isEnabled()
