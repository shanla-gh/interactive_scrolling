"""Open-palm Play/Pause toggle (Brief 012, M82): dispatcher, Co-op and controller paths.

The gesture lifecycle (hold, release, dropout) is in ``tests/unit/test_gesture_engine.py``;
the page behaviour (pause, resume, stale state, manual change, advertisement) in
``tests/browser/test_extension_end_to_end.py``.
"""

from __future__ import annotations

import threading
import time

from interactive_scrolling.actions.dispatcher import ActionDispatcher
from interactive_scrolling.actions.types import ActionStatus, ActionType, ControlMode
from interactive_scrolling.integrations.youtube import protocol
from interactive_scrolling.integrations.youtube.controller import YouTubeShortsController
from tests.helpers import wait_until
from tests.integration.test_coop import G, event, final, join, pair  # noqa: F401


def _records(dispatcher: ActionDispatcher) -> list:
    records: list = []
    dispatcher.add_record_listener(records.append)
    return records


def test_the_open_palm_maps_to_toggle_playback_by_default() -> None:
    from interactive_scrolling.actions.types import DEFAULT_MAPPING

    assert DEFAULT_MAPPING[G.STOP_GESTURE] is ActionType.TOGGLE_PLAYBACK
    assert DEFAULT_MAPPING[G.INDEX_SWIPE_UP] is ActionType.NEXT_SHORT  # unchanged
    assert DEFAULT_MAPPING[G.HALF_HEART] is ActionType.LIKE_SHORT


def test_gesture_test_mode_never_toggles(pair) -> None:  # noqa: F811
    _, _, _, browser, host_dispatcher, _ = pair
    host_dispatcher.set_mode(ControlMode.GESTURE_TEST)
    records = _records(host_dispatcher)
    record = host_dispatcher.submit(event(G.STOP_GESTURE))
    assert wait_until(lambda: final(records, record.record_id) is not None)
    assert final(records, record.record_id).status is ActionStatus.NOT_EXECUTED
    assert browser.executed == []


def test_emergency_disable_blocks_the_palm_and_is_separate_from_it(pair) -> None:  # noqa: F811
    _, _, _, browser, host_dispatcher, _ = pair
    host_dispatcher.set_mode(ControlMode.LIVE_CONTROL)
    records = _records(host_dispatcher)
    first = host_dispatcher.submit(event(G.STOP_GESTURE))
    assert wait_until(lambda: final(records, first.record_id) is not None)
    assert browser.executed == [ActionType.TOGGLE_PLAYBACK]
    # The palm toggled playback but did not switch gesture control off.
    assert host_dispatcher.mode is ControlMode.LIVE_CONTROL
    host_dispatcher.emergency_disable()
    time.sleep(2.1)  # past the toggle's own cooldown
    second = host_dispatcher.submit(event(G.STOP_GESTURE))
    assert wait_until(lambda: final(records, second.record_id) is not None)
    assert final(records, second.record_id).status is not ActionStatus.SUCCEEDED
    assert browser.executed == [ActionType.TOGGLE_PLAYBACK]


def test_guest_with_shared_control_toggles_and_without_it_is_refused(pair) -> None:  # noqa: F811
    host, guest, code, browser, host_dispatcher, guest_dispatcher = pair
    host_dispatcher.set_mode(ControlMode.LIVE_CONTROL)
    records = _records(guest_dispatcher)
    join(host, guest, code, guest_dispatcher)
    record = guest_dispatcher.submit(event(G.STOP_GESTURE))
    assert wait_until(lambda: final(records, record.record_id) is not None)
    assert final(records, record.record_id).status is ActionStatus.SUCCEEDED
    assert browser.executed == [ActionType.TOGGLE_PLAYBACK]
    host.set_shared_control(False)
    assert wait_until(lambda: not guest.shared_control)
    record = guest_dispatcher.submit(event(G.STOP_GESTURE))
    assert wait_until(lambda: final(records, record.record_id) is not None)
    assert "shared control is off" in final(records, record.record_id).reason
    assert browser.executed == [ActionType.TOGGLE_PLAYBACK]


def test_simultaneous_palms_of_host_and_guest_toggle_once(pair) -> None:  # noqa: F811
    host, guest, code, browser, host_dispatcher, guest_dispatcher = pair
    browser.delay_s = 0.2
    host_dispatcher.set_mode(ControlMode.LIVE_CONTROL)
    join(host, guest, code, guest_dispatcher)
    threads = [
        threading.Thread(target=lambda: host_dispatcher.submit(event(G.STOP_GESTURE))),
        threading.Thread(target=lambda: guest_dispatcher.submit(event(G.STOP_GESTURE))),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    time.sleep(1.0)
    assert browser.executed == [ActionType.TOGGLE_PLAYBACK]


# ---------------------------------------------------------------- controller decisions


class _Bridge:
    """A bridge with one connected browser whose Shorts report is ``shorts``."""

    listening = True
    error = None

    def __init__(self, paused: bool | None, seq: int | None = 100) -> None:
        from interactive_scrolling.integrations.youtube.bridge import ClientInfo

        self.shorts = protocol.ShortsTab(
            tab_id=1,
            video_id="abcdefghijk",
            visible=True,
            has_video=True,
            video_ready=True,
            paused=paused,
            liked=False,
            signed_in=True,
            playback_seq=seq,
        )
        self.context = protocol.Context(True, 1.0, self.shorts)
        self.client = ClientInfo("c1", "edge", "0.6.0", 0, self.context, 0, 4)
        self.sent: list[tuple[str, bool | None]] = []
        self.answer_paused: bool | None = None

    def clients(self):  # type: ignore[no-untyped-def]
        return [self.client]

    def request(
        self, client_id, request_id, action, video_id, timeout_s, tab_id=None, expect_paused=None
    ):  # type: ignore[no-untyped-def]
        self.sent.append((action, expect_paused))
        paused = (not expect_paused) if expect_paused is not None else None
        return protocol.CommandResult(
            request_id, "succeeded", "", paused=paused, playback_seq=101 + len(self.sent)
        )

    def cancel_all(self) -> None:
        pass


def _controller(bridge: _Bridge) -> YouTubeShortsController:
    from interactive_scrolling.core.timing import now_ns

    controller = YouTubeShortsController(bridge, clock=now_ns)  # type: ignore[arg-type]
    now = now_ns()
    bridge.client.connected_ns = now
    bridge.client.context_ns = now
    return controller


def test_unknown_playback_state_is_never_toggled_blindly() -> None:
    bridge = _Bridge(paused=None)
    controller = _controller(bridge)
    found, reason = controller._target(ActionType.TOGGLE_PLAYBACK)
    assert found is not None, reason
    result = controller.execute(ActionType.TOGGLE_PLAYBACK, "a" * 32, 1.0)
    assert result.status is ActionStatus.REJECTED and "unknown" in result.reason
    assert bridge.sent == []


def test_second_palm_uses_the_confirmed_result_until_the_page_reports_newer() -> None:
    bridge = _Bridge(paused=False, seq=100)
    controller = _controller(bridge)
    found, reason = controller._target(ActionType.TOGGLE_PLAYBACK)
    assert found is not None, reason
    first = controller.execute(ActionType.TOGGLE_PLAYBACK, "a" * 32, 1.0)
    assert first.status is ActionStatus.SUCCEEDED and bridge.sent[-1] == (
        "toggle_playback",
        False,
    )
    # The page has not reported the pause yet (its report still says playing, counter 100):
    # the next palm is decided on the confirmed result ("paused") and resumes.
    controller.execute(ActionType.TOGGLE_PLAYBACK, "b" * 32, 1.0)
    assert bridge.sent[-1] == ("toggle_playback", True)
