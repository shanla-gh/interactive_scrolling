"""Brief 015.2 (M141): action registry, router and Auto Scroll."""

from __future__ import annotations

import time

from interactive_scrolling.actions.auto_scroll import MAX_FAILURES, AutoScroll
from interactive_scrolling.actions.dispatcher import ActionDispatcher
from interactive_scrolling.actions.registry import (
    SPECS,
    ActionOutcome,
    ActionRouter,
    check_consistency,
)
from interactive_scrolling.actions.types import (
    ActionResult,
    ActionStatus,
    ActionType,
    ControllerCheck,
    ControlMode,
)
from interactive_scrolling.gestures.types import GestureEvent, GestureType
from interactive_scrolling.integrations.coop import protocol as coop
from interactive_scrolling.vision.landmarks import Handedness
from tests.helpers import wait_until


class Controller:
    def __init__(self, status: ActionStatus = ActionStatus.SUCCEEDED) -> None:
        self.executed: list[ActionType] = []
        self.status = status

    def check(self, action: ActionType) -> ControllerCheck:
        return ControllerCheck(True)

    def execute(self, action: ActionType, request_id: str, timeout_s: float) -> ActionResult:
        self.executed.append(action)
        return ActionResult(self.status)

    def cancel_all(self) -> None:
        pass


def test_registry_is_consistent_and_matches_the_session_rules() -> None:
    assert check_consistency() == []
    shareable = {a.value for a, s in SPECS.items() if s.shareable}
    assert shareable == set(coop.SHARED_ACTIONS)  # the session's own list stays authoritative
    assert not SPECS[ActionType.REFRESH_FEED].shareable  # a guest never reloads a browser
    assert SPECS[ActionType.TOGGLE_AUTO_SCROLL].target == "app"


def test_router_runs_buttons_through_the_controller_and_reports_outcomes() -> None:
    controller = Controller()
    dispatcher = ActionDispatcher(controller)
    router = ActionRouter(dispatcher)
    seen: list[ActionOutcome] = []
    router.add_outcome_listener(seen.append)
    router.add_request_check(lambda a, s: "paused by you" if a is ActionType.NEXT_SHORT else None)
    assert router.request(ActionType.REFRESH_FEED)
    assert router.request(ActionType.NEXT_SHORT, "auto")
    assert wait_until(lambda: len(seen) == 2)
    assert seen[0].succeeded and seen[0].source == "button" and seen[0].trigger == "refresh"
    assert seen[1].status is ActionStatus.REJECTED and seen[1].reason == "paused by you"
    assert controller.executed == [ActionType.REFRESH_FEED]
    router.shutdown()
    dispatcher.shutdown()


def test_gesture_outcomes_reach_listeners_once_and_app_actions_need_no_browser() -> None:
    dispatcher = ActionDispatcher(None)  # no browser connected
    router = ActionRouter(dispatcher)
    calls: list[str] = []
    router.register_app_handler(
        ActionType.TOGGLE_AUTO_SCROLL,
        lambda source: calls.append(source) or ActionResult(ActionStatus.SUCCEEDED),
    )
    seen: list[ActionOutcome] = []
    router.add_outcome_listener(seen.append)
    dispatcher.set_mapping({GestureType.HALF_HEART: ActionType.TOGGLE_AUTO_SCROLL})
    dispatcher.set_mode(ControlMode.LIVE_CONTROL)
    event = GestureEvent(GestureType.HALF_HEART, time.perf_counter_ns(), 1, Handedness.RIGHT)
    dispatcher.submit(event)
    assert wait_until(lambda: len(seen) == 1)
    assert seen[0].succeeded and seen[0].source == "gesture" and calls == ["local"]
    time.sleep(0.2)
    assert len(seen) == 1  # queued, dispatched and final records: one outcome
    router.shutdown()
    dispatcher.shutdown()


def _auto() -> tuple[AutoScroll, list[ActionType], list[float]]:
    asked: list[ActionType] = []
    now = [100.0]
    auto = AutoScroll(lambda action, source: asked.append(action) or True, clock=lambda: now[0])
    return auto, asked, now


def test_auto_scroll_is_off_until_switched_on_and_advances_once_per_play_through() -> None:
    auto, asked, now = _auto()
    auto.observe("a", 0, False, False)
    auto.observe("a", 1, False, False)
    assert asked == []  # off by default
    assert auto.set_enabled(True).status is ActionStatus.SUCCEEDED
    auto.observe("a", 1, False, False)  # the Short playing when switched on counts from now
    auto.observe("a", 1, False, False)
    assert asked == []
    now[0] += 5
    assert auto.observe("a", 2, False, False) is True
    assert auto.observe("a", 3, False, False) is False  # waits for the move to finish
    auto.on_outcome(ActionOutcome(ActionType.NEXT_SHORT, ActionStatus.SUCCEEDED, "auto"))
    auto.observe("b", 0, False, False)
    now[0] += 5
    auto.observe("b", 0, True, False)  # paused: not finished
    assert asked == [ActionType.NEXT_SHORT]


def test_auto_scroll_never_skips_an_advertisement() -> None:
    auto, asked, now = _auto()
    auto.set_enabled(True)
    auto.observe("ad1", 0, False, True)
    now[0] += 5
    auto.observe("ad1", 3, False, True)
    auto.observe("ad1", 3, False, False)  # the ad's own loops never count afterwards
    assert asked == []


def test_failures_and_emergency_stop_switch_it_off_for_good() -> None:
    auto, asked, now = _auto()
    auto.set_enabled(True)
    auto.observe("a", 0, False, False)
    for loops in range(1, MAX_FAILURES + 1):
        now[0] += 5
        auto.observe("a", loops, False, False)
        auto.on_outcome(
            ActionOutcome(ActionType.NEXT_SHORT, ActionStatus.REJECTED, "auto", "no next Short")
        )
    assert not auto.enabled and "no next Short" in auto.message
    assert len(asked) == MAX_FAILURES  # no navigation loop
    auto.set_enabled(True)
    auto.emergency_off("emergency stop")
    assert not auto.enabled and "Switch it on again" in auto.message
    now[0] += 5
    auto.observe("a", 9, False, False)
    assert len(asked) == MAX_FAILURES  # nothing restarts by itself
    assert auto.toggle("guest").status is ActionStatus.REJECTED
    auto.set_allowed(False)
    assert auto.set_enabled(True).status is ActionStatus.REJECTED
