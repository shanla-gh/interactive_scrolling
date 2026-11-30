"""Brief 015.2 (M144): the Watch workspace in the real window."""

from __future__ import annotations

import time

from interactive_scrolling.actions.types import ActionType, ControlMode
from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.gestures.types import GestureEvent
from interactive_scrolling.gestures.types import GestureType as G
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from interactive_scrolling.vision.landmarks import Handedness
from tests.helpers import ScriptedTracker, camera_factory
from tests.unit.test_watch_studio import FakePlayer


def test_workspace_switch_routes_gestures_without_touching_live_control(qtbot) -> None:  # type: ignore[no-untyped-def]
    services = offline_services()
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=lambda: ScriptedTracker(),
        services=services,
    )
    qtbot.addWidget(window)
    window.watch._factory = FakePlayer
    dispatcher = services.dispatcher
    assert dispatcher.mode is ControlMode.TRACKING_ONLY
    window.workspace_control.select("watch")
    assert window.workspace_name == "watch" and window.center.currentWidget() is window.watch_scroll
    assert dispatcher.mode is ControlMode.TRACKING_ONLY  # switching never starts live control
    assert dispatcher.mapping[G.INDEX_SWIPE_RIGHT] is ActionType.WATCH_SEEK_FORWARD
    assert dispatcher.mapping[G.HALF_HEART] is ActionType.NONE
    assert window.watch.add("a1b2c3d4e5f") is None
    dispatcher.set_mode(ControlMode.LIVE_CONTROL)
    dispatcher.submit(GestureEvent(G.STOP_GESTURE, time.perf_counter_ns(), 1, Handedness.RIGHT))
    qtbot.waitUntil(lambda: window.watch.paused, timeout=5000)  # open palm paused the video
    assert window.watch.player.calls[-1][1] is True
    window.workspace_control.select("doomscroll")
    assert dispatcher.mapping == services.user_settings.mapping  # the user's own mapping again
    window.watch.shutdown()
