"""Brief 015.2 (M141): Auto Scroll and Refresh in the real window."""

from __future__ import annotations

from dataclasses import dataclass

from interactive_scrolling.actions.types import (
    ActionResult,
    ActionStatus,
    ActionType,
    ControllerCheck,
)
from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from interactive_scrolling.ui.responsive import label
from tests.helpers import ScriptedTracker, camera_factory


@dataclass
class Status:
    feed: tuple | None
    loops: int = 0
    ad: bool | None = False
    rate: float | None = 1.0


class Controller:
    def __init__(self) -> None:
        self.executed: list[ActionType] = []

    def status(self) -> None:
        return None

    def check(self, action: ActionType) -> ControllerCheck:
        return ControllerCheck(True)

    def execute(self, action: ActionType, request_id: str, timeout_s: float) -> ActionResult:
        self.executed.append(action)
        return ActionResult(ActionStatus.SUCCEEDED)

    def cancel_all(self) -> None:
        pass

    def __getattr__(self, name: str):  # type: ignore[no-untyped-def]
        return lambda *a, **k: None


def test_auto_scroll_follows_play_throughs_and_stops_on_emergency(qtbot) -> None:  # type: ignore[no-untyped-def]
    services = offline_services()
    controller = Controller()
    services.controller = controller
    services.dispatcher.set_controller(controller)
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=lambda: ScriptedTracker(),
        services=services,
    )
    qtbot.addWidget(window)
    assert not window.auto_scroll_button.isChecked()  # off by default
    window._follow_auto_scroll(Status(("aaaaaaaaaaa", False, 3.0), loops=1))
    window.auto_scroll_button.click()
    qtbot.waitUntil(lambda: label(window.auto_scroll_button) == "Auto Scroll: on")
    window._follow_auto_scroll(Status(("aaaaaaaaaaa", False, 3.0), loops=1))
    window._follow_auto_scroll(Status(("aaaaaaaaaaa", False, 0.2), loops=2))
    qtbot.waitUntil(lambda: controller.executed == [ActionType.NEXT_SHORT])
    window.refresh_button.click()
    window.refresh_button.click()  # a second press while refreshing is ignored
    qtbot.waitUntil(lambda: label(window.refresh_button) == "Refresh")
    assert controller.executed == [ActionType.NEXT_SHORT, ActionType.REFRESH_FEED]
    window.emergency_disable()
    qtbot.waitUntil(lambda: not window.auto_scroll_button.isChecked())
    assert "Switch it on again" in window.auto_scroll_button.toolTip()
