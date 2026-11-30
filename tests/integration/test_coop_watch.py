"""Brief 015.2 (M144): Watch Studio messages inside the encrypted session."""

from __future__ import annotations

from interactive_scrolling.watch.queue import MAX_ENTRIES, WatchQueue
from tests.helpers import wait_until
from tests.integration.test_coop import join, pair  # noqa: F401 - fixture


def test_watch_messages_wait_for_approval_and_a_full_queue_crosses(pair) -> None:  # noqa: F811
    host, guest, code, _browser, _hd, guest_dispatcher = pair
    at_host, at_guest = [], []
    host.on_watch, guest.on_watch = at_host.append, at_guest.append
    join(host, guest, code, guest_dispatcher, approve=False)
    assert not guest.send_watch({"op": "add", "video": "a1b2c3d4e5f"})
    assert not host.send_watch({"op": "state"})
    host.approve()
    assert wait_until(lambda: guest.approved)
    q = WatchQueue(host="H" * 24)
    for i in range(MAX_ENTRIES):
        q.add(f"v{i:010d}", "N" * 24)
    assert host.send_watch(q.state())
    assert wait_until(lambda: len(at_guest) == 1)
    assert len(at_guest[0]["entries"]) == MAX_ENTRIES
    assert guest.send_watch({"op": "add", "video": "a1b2c3d4e5f"})
    guest.send_watch({"op": "format_disk"})  # unknown operations are refused by the session
    assert wait_until(lambda: len(at_host) >= 1)
    assert [m["op"] for m in at_host] == ["add"]
