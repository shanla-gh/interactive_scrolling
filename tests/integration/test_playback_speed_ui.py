"""Brief 015 (M124): the window's playback-speed control."""

from __future__ import annotations

from dataclasses import dataclass

from interactive_scrolling.actions.types import ActionResult, ActionStatus
from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from tests.helpers import ScriptedTracker, camera_factory


@dataclass
class Status:
    rate: float | None
    feed: tuple | None


class FakeController:
    def __init__(self) -> None:
        self.calls: list[float] = []

    def status(self) -> None:  # the window polls; nothing to report here
        return None

    def __getattr__(self, name: str):  # type: ignore[no-untyped-def]
        return lambda *a, **k: None  # other calls the window makes are irrelevant here

    def set_playback_rate(self, rate: float, request_id: str) -> ActionResult:
        self.calls.append(rate)
        return ActionResult(ActionStatus.SUCCEEDED, "", f"{rate:g}x")


def test_chosen_speed_follows_new_shorts_once_each(qtbot) -> None:  # type: ignore[no-untyped-def]
    services = offline_services()
    controller = FakeController()
    services.controller = controller
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=lambda: ScriptedTracker(),
        services=services,
    )
    qtbot.addWidget(window)
    window._follow_speed(Status(None, None))
    assert not window.speed_combo.isEnabled()  # no Short: nothing to change
    window._follow_speed(Status(1.0, ("aaaaaaaaaaa", False, 1.0)))
    assert window.speed_combo.isEnabled() and controller.calls == []  # already 1x
    window.speed_combo.setCurrentIndex(window.speed_combo.findData(1.5))
    window._speed_chosen(window.speed_combo.currentIndex())
    qtbot.waitUntil(lambda: controller.calls == [1.5])
    window._follow_speed(Status(1.5, ("aaaaaaaaaaa", False, 2.0)))
    assert controller.calls == [1.5]  # YouTube plays it: nothing more
    window._follow_speed(Status(1.0, ("bbbbbbbbbbb", False, 0.0)))  # next Short started at 1x
    qtbot.waitUntil(lambda: controller.calls == [1.5, 1.5])
    window._follow_speed(Status(1.0, ("bbbbbbbbbbb", False, 0.5)))  # YouTube refused: no loop
    qtbot.wait(100)
    assert controller.calls == [1.5, 1.5]
    assert "YouTube plays 1x" in window.speed_combo.toolTip()
