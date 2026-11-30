"""Brief 015.2 (M147): multiplayer reliability beyond the Brief 008-015 cases.

Already covered elsewhere: wrong, malformed and expired invitations, a second guest after the
first, host shutdown, dropped connections and reconnects, removal, rate limits, forged and
replayed messages. Here: simultaneous joins, the session ending while voice and Watch traffic
flows, and revoked shared control.
"""

from __future__ import annotations

import threading
import time
import uuid

from interactive_scrolling.actions.types import ActionStatus, ActionType, ControlMode
from interactive_scrolling.integrations.coop.session import CoopError, CoopGuest
from tests.helpers import wait_until
from tests.integration.test_coop import join, pair  # noqa: F401 - fixture


def test_simultaneous_joins_admit_exactly_one_guest(pair) -> None:  # noqa: F811
    host, _guest, code, browser, host_dispatcher, _gd = pair
    host_dispatcher.set_mode(ControlMode.LIVE_CONTROL)
    guests = [CoopGuest(f"Racer {i}") for i in range(5)]
    outcome: dict[int, str] = {}
    start = threading.Barrier(len(guests))

    def run(i: int) -> None:
        start.wait()
        try:
            guests[i].connect("127.0.0.1", host.port, code)
            outcome[i] = "joined"
        except CoopError as exc:
            outcome[i] = str(exc)

    threads = [threading.Thread(target=run, args=(i,)) for i in range(len(guests))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(15)
    assert wait_until(lambda: host.status().pending_approval)
    joined = [i for i, o in outcome.items() if o == "joined"]
    assert len(outcome) == len(guests)
    assert len(joined) == 1, outcome  # exactly one; the others are told why
    assert all("already has a guest" in o for i, o in outcome.items() if i not in joined)
    winner = guests[joined[0]]
    assert host.status().peer == winner.name
    host.approve()
    assert wait_until(lambda: winner.approved)
    result = winner.request(ActionType.NEXT_SHORT, uuid.uuid4().hex, 3.0)
    assert result.status is ActionStatus.SUCCEEDED and browser.executed == [ActionType.NEXT_SHORT]
    for g in guests:
        g.disconnect()


def test_session_end_while_voice_and_watch_traffic_flows(pair) -> None:  # noqa: F811
    host, guest, code, _browser, _hd, guest_dispatcher = pair
    received: list[dict] = []
    host.on_voice = received.append
    host.on_watch = received.append
    join(host, guest, code, guest_dispatcher)
    errors: list[BaseException] = []
    stop = threading.Event()

    def chatter() -> None:
        try:
            while not stop.is_set():
                guest.send_watch({"op": "add", "video": "a1b2c3d4e5f"})
                guest.send_voice({"op": "level", "level": 0.1})
                time.sleep(0.06)
        except BaseException as exc:
            errors.append(exc)

    worker = threading.Thread(target=chatter)
    worker.start()
    assert wait_until(lambda: len(received) >= 4)
    host.stop()  # the Host ends the session mid-traffic
    assert wait_until(lambda: not guest.connected, timeout_s=5)
    stop.set()
    worker.join(5)
    assert not errors, errors  # sending after the end fails quietly, never raises
    assert guest.send_watch({"op": "add", "video": "a1b2c3d4e5f"}) is False
    assert guest.send_voice({"op": "level", "level": 0.1}) is False
    assert host.send_watch({"op": "state"}) is False


def test_revoked_shared_control_stops_guest_actions_but_not_the_session(pair) -> None:  # noqa: F811
    host, guest, code, browser, host_dispatcher, guest_dispatcher = pair
    host_dispatcher.set_mode(ControlMode.LIVE_CONTROL)
    join(host, guest, code, guest_dispatcher)
    assert (
        guest.request(ActionType.NEXT_SHORT, uuid.uuid4().hex, 3.0).status is ActionStatus.SUCCEEDED
    )
    host.set_shared_control(False)
    assert wait_until(lambda: not guest.status().shared_control)
    refused = guest.request(ActionType.NEXT_SHORT, uuid.uuid4().hex, 3.0)
    assert refused.status is ActionStatus.REJECTED
    assert guest.connected and guest.send_watch({"op": "add", "video": "a1b2c3d4e5f"})
    host.set_shared_control(True)
    assert wait_until(lambda: guest.status().shared_control)
    time.sleep(0.6)  # the shared cooldown
    assert (
        guest.request(ActionType.NEXT_SHORT, uuid.uuid4().hex, 3.0).status is ActionStatus.SUCCEEDED
    )
    assert browser.executed == [ActionType.NEXT_SHORT, ActionType.NEXT_SHORT]
