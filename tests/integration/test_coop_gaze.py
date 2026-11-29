"""Doomscroll Together gaze sharing (Brief 011): consent, transport rule, validation, abuse.

The real host and guest run over loopback (which counts as "this computer", allowed); the
encrypted-network rule is checked by forcing the host's transport flag off.
"""

from __future__ import annotations

import math
import time

import pytest

from interactive_scrolling.actions.types import ControlMode
from interactive_scrolling.integrations.coop import gaze as g
from interactive_scrolling.integrations.coop import protocol as p
from tests.helpers import wait_until
from tests.integration.test_coop import join, pair  # noqa: F401 - fixture


def connect_sharing(pair, guest_consent=True, host_consent=True):  # type: ignore[no-untyped-def]  # noqa: F811
    host, guest, code, _browser, _hd, guest_dispatcher = pair
    received: list[tuple] = []
    cleared: list[bool] = []
    host.on_gaze = lambda name, u, v, inside: received.append((name, u, v, inside))
    host.on_gaze_clear = lambda: cleared.append(True)
    host.set_gaze_consent(host_consent)
    guest.gaze.consent = guest_consent
    join(host, guest, code, guest_dispatcher)
    assert wait_until(lambda: host.gaze.guest_capable)
    if host_consent:
        assert wait_until(lambda: guest.gaze.host_share)
    return host, guest, received, cleared


def send_now(guest, u, v, inside):  # type: ignore[no-untyped-def]
    guest.gaze.last_sent = -1e9  # bypass the 10 per second sender limit for the test
    return guest.send_gaze(u, v, inside)


def test_shared_gaze_reaches_the_host_only_with_both_consents(pair) -> None:  # noqa: F811
    host, guest, received, _ = connect_sharing(pair)
    host.gaze.context_since = 0.0  # no recent Short change
    assert guest.gaze.secure is True  # loopback: this computer
    assert send_now(guest, 0.25, 0.5, True)
    assert wait_until(lambda: received == [("Player 2", 0.25, 0.5, True)])
    # Either side withdrawing stops it at once.
    guest.set_gaze_consent(False)
    assert wait_until(lambda: host.gaze.guest_consent is False)
    assert not send_now(guest, 0.3, 0.5, True)
    guest.set_gaze_consent(True)
    assert wait_until(lambda: host.gaze.guest_consent is True)
    host.set_gaze_consent(False)
    assert wait_until(lambda: guest.gaze.host_share is False)
    assert not send_now(guest, 0.3, 0.5, True)
    assert len(received) == 1


def test_enabling_eye_tracking_alone_shares_nothing(pair) -> None:  # noqa: F811
    host, guest, received, _ = connect_sharing(pair, guest_consent=False)
    host.gaze.context_since = 0.0
    assert not send_now(guest, 0.5, 0.5, True)
    # Even a hand-crafted message is refused while the guest has not agreed.
    guest._send(g.position_payload(host.gaze.context, 0.5, 0.5, True))
    time.sleep(0.3)
    assert received == []
    assert host.gaze.dropped.get("sharing not agreed or connection not encrypted", 0) >= 1


def test_unencrypted_network_keeps_sharing_off(pair) -> None:  # noqa: F811
    host, guest, received, _ = connect_sharing(pair)
    host.gaze.secure = False  # as on an ordinary Wi-Fi (local network kind)
    host.gaze.context_since = 0.0
    guest._send(g.position_payload(host.gaze.context, 0.5, 0.5, True))
    time.sleep(0.3)
    assert received == []
    assert g.secure_transport("vpn") and g.secure_transport("loopback")
    assert not g.secure_transport("local") and not g.secure_transport("public")


def test_positions_about_another_short_are_dropped(pair) -> None:  # noqa: F811
    host, guest, received, _ = connect_sharing(pair)
    host.gaze.context_since = 0.0
    old = host.gaze.context
    host.set_gaze_context("another short")
    assert wait_until(lambda: guest.gaze.context == old + 1)
    # Within the grace period (screen-sharing delay) nothing is accepted.
    assert send_now(guest, 0.5, 0.5, True)
    time.sleep(0.3)
    assert received == [] and host.gaze.dropped.get("another Short", 0) == 1
    host.gaze.context_since = 0.0
    guest._send(g.position_payload(old, 0.5, 0.5, True))  # a stale context number
    time.sleep(0.3)
    assert received == []


@pytest.mark.parametrize(
    "payload",
    [
        {"type": "gaze", "ctx": 0, "u": math.nan, "v": 0.5, "inside": True},
        {"type": "gaze", "ctx": 0, "u": math.inf, "v": 0.5, "inside": True},
        {"type": "gaze", "ctx": 0, "u": 9.0, "v": 0.5, "inside": False},
        {"type": "gaze", "ctx": 0, "u": "0.5", "v": 0.5, "inside": True},
        {"type": "gaze", "ctx": 0, "u": 0.5, "v": 0.5, "inside": "yes"},
        {"type": "gaze", "ctx": 0, "u": 1.2, "v": 0.5, "inside": True},
        {"type": "gaze", "ctx": -1, "u": 0.5, "v": 0.5, "inside": True},
        {"type": "gaze", "ctx": 0, "u": None, "v": None, "inside": True},
        {"type": "gaze", "ctx": True, "u": 0.5, "v": 0.5, "inside": True},
    ],
)
def test_malformed_gaze_messages_are_rejected(payload) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(p.CoopProtocolError):
        g.parse_position(payload)


def test_gaze_cannot_trigger_actions_and_is_rate_limited(pair) -> None:  # noqa: F811
    host, guest, received, _ = connect_sharing(pair)
    _, _, _, browser, host_dispatcher, _ = pair
    host_dispatcher.set_mode(ControlMode.LIVE_CONTROL)
    host.gaze.context_since = 0.0
    # An attempt to smuggle an action into a gaze message is just an invalid gaze message.
    guest._send({"type": "gaze", "ctx": host.gaze.context, "action": "next_short", "u": 0.5})
    for i in range(g.MAX_PER_S + 10):
        guest._send(g.position_payload(host.gaze.context, 0.5, 0.01 * i, True))
    assert wait_until(lambda: host.gaze.dropped.get("rate limit", 0) >= 5, timeout_s=3)
    assert len(received) <= g.MAX_PER_S
    time.sleep(0.3)
    assert browser.executed == []  # no gaze message ever reached the dispatcher
    assert host_dispatcher.mode is ControlMode.LIVE_CONTROL


def test_session_end_and_disconnect_clear_the_friend(pair) -> None:  # noqa: F811
    host, guest, _received, cleared = connect_sharing(pair)
    guest.disconnect()
    assert wait_until(lambda: len(cleared) >= 1)
    assert host.gaze.guest_consent is False and host.gaze.guest_capable is False


def test_guest_sends_at_most_ten_positions_per_second(pair) -> None:  # noqa: F811
    _host, guest, _received, _ = connect_sharing(pair)
    sent = sum(guest.send_gaze(0.5, 0.5, True) for _ in range(50))
    assert sent == 1  # the newest position, then nothing until 100 ms have passed
