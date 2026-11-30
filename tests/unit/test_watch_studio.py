"""Brief 015.2 (M144): Watch Studio queue, routing and Host-authoritative playback."""

from __future__ import annotations

import json

import pytest
from PySide6.QtCore import QObject, Signal

from interactive_scrolling.actions.registry import mapping_for
from interactive_scrolling.actions.types import (
    DEFAULT_MAPPING,
    MAPPABLE_ACTIONS,
    ActionStatus,
    ActionType,
    MappingError,
    validate_mapping,
)
from interactive_scrolling.gestures.types import GestureType as G
from interactive_scrolling.integrations.coop import protocol as p
from interactive_scrolling.watch.queue import (
    MAX_ENTRIES,
    QueueError,
    WatchQueue,
    parse_state,
    video_id_of,
)

V = ["a1b2c3d4e5f", "b1b2c3d4e5f", "c1b2c3d4e5f", "d1b2c3d4e5f"]


def test_links_and_ids() -> None:
    assert video_id_of("https://www.youtube.com/watch?v=a1b2c3d4e5f&t=3") == "a1b2c3d4e5f"
    assert video_id_of("https://youtu.be/a1b2c3d4e5f") == "a1b2c3d4e5f"
    assert video_id_of("a1b2c3d4e5f") == "a1b2c3d4e5f"
    assert video_id_of("https://evil.example/watch?v=a1b2c3d4e5f") is None


def test_queue_permissions_follow_the_brief() -> None:
    q = WatchQueue(host="Sam")
    mine = q.add(V[0], "Sam")
    theirs = q.add(V[1], "Alex")
    extra = q.add(V[2], "Sam")
    q.select(0)
    with pytest.raises(QueueError):
        q.remove(mine.id, "Sam")  # the playing video
    with pytest.raises(QueueError):
        q.remove(extra.id, "Alex")  # someone else's entry, no permission
    with pytest.raises(QueueError):
        q.move(extra.id, 1, "Alex")  # reordering is the Host's
    q.remove(theirs.id, "Alex")  # their own pending entry
    q.guest_manage = True
    q.move(extra.id, 1, "Alex")  # with the Host's permission
    assert q.next() is not None and q.next() is None  # the end: nothing else is chosen
    with pytest.raises(QueueError):
        q.apply_request({"op": "select", "index": 0}, "Alex")


def test_a_full_queue_state_fits_one_session_message() -> None:
    q = WatchQueue(host="H" * 24)
    for i in range(MAX_ENTRIES):
        q.add(f"{i:011d}"[:11].replace("0", "a"), "N" * 24)
    with pytest.raises(QueueError):
        q.add(V[0], "x")
    text = p.sign(b"k" * 32, {**q.state(), "seq": 10**9, "ms": 10**12})
    assert len(text.encode()) <= p.MAX_MESSAGE_BYTES
    state = parse_state(json.loads(text), -1)
    assert len(state["entries"]) == MAX_ENTRIES
    with pytest.raises(QueueError):
        parse_state({**q.state(), "entries": [["x", "not-an-id", "a"]]}, -1)


def test_watch_routing_is_fixed_and_never_offered_as_a_mapping() -> None:
    queue = mapping_for("watch", DEFAULT_MAPPING, "queue")
    single = mapping_for("watch", DEFAULT_MAPPING, "single")
    assert (
        queue[G.INDEX_SWIPE_UP] is ActionType.WATCH_NEXT
        and single[G.INDEX_SWIPE_UP] is ActionType.NONE
    )
    assert queue[G.INDEX_SWIPE_RIGHT] is ActionType.WATCH_SEEK_FORWARD
    assert queue[G.STOP_GESTURE] is ActionType.WATCH_TOGGLE_PLAYBACK
    assert queue[G.HALF_HEART] is ActionType.NONE  # no likes in Watch
    assert mapping_for("doomscroll", DEFAULT_MAPPING) == DEFAULT_MAPPING
    assert ActionType.WATCH_NEXT not in MAPPABLE_ACTIONS
    with pytest.raises(MappingError):
        validate_mapping({G.HALF_HEART: ActionType.WATCH_NEXT})


class FakePlayer(QObject):
    changed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple] = []
        self.position = -1.0

    def follow(self, video, paused, position, rate=1.0) -> None:  # type: ignore[no-untyped-def]
        self.calls.append((video, paused, round(position, 1), rate))

    def shutdown(self) -> None:
        pass


def _pair(qtbot):  # type: ignore[no-untyped-def]
    from interactive_scrolling.watch.controller import WatchController

    now = [0.0]
    host = WatchController(player_factory=FakePlayer, clock=lambda: now[0])
    guest = WatchController(player_factory=FakePlayer, clock=lambda: now[0])
    allowed = [True]
    host.guest_may_control = lambda: allowed[0]
    host.sync_session("host", True, "Sam", "Alex", lambda m: guest.on_session_message(m) or True)
    guest.sync_session("guest", True, "Alex", "Sam", lambda m: host.on_session_message(m) or True)
    return host, guest, now, allowed


def test_host_plays_the_guest_follows_and_requests_need_permission(qtbot) -> None:  # type: ignore[no-untyped-def]
    host, guest, now, allowed = _pair(qtbot)
    assert host.add(V[0]) is None
    qtbot.waitUntil(lambda: guest.player is not None and bool(guest.player.calls))
    assert guest.player.calls[-1] == (V[0], False, 0.0, 1.0)
    guest.add(V[1])  # a Guest's request
    qtbot.waitUntil(lambda: len(host.entries) == 2 and len(guest.entries) == 2)
    now[0] = 20.0
    assert host.control(ActionType.WATCH_SEEK_BACK).status is ActionStatus.SUCCEEDED
    assert host.player.calls[-1][2] == 10.0  # 20 s played, back 10
    allowed[0] = False
    guest.control(ActionType.WATCH_NEXT)
    qtbot.wait(50)
    assert host.current == 0  # control not allowed: nothing happens
    allowed[0] = True
    guest.control(ActionType.WATCH_NEXT)
    qtbot.waitUntil(lambda: host.current == 1 and guest.current == 1)
    qtbot.waitUntil(lambda: guest.player.calls[-1][0] == V[1])
    assert host.control(ActionType.WATCH_NEXT).status is ActionStatus.REJECTED  # end of queue
    host.player.changed.emit("ended")
    assert host.paused and "ended" in host.message  # the queue ended: playback stops
    host.set_mode("single")
    assert host.control(ActionType.WATCH_PREVIOUS).status is ActionStatus.REJECTED
    # The session ends: the Guest stops following, its player closes.
    guest.sync_session("off", False, "Alex", None, None)
    assert guest.role == "solo" and guest.player is None and guest.video is None
    host.shutdown()
    guest.shutdown()
