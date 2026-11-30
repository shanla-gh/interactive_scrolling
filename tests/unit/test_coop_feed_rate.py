"""Brief 015 (M120): the Shared Feed carries the Host's real speed and the feed's owner."""

from __future__ import annotations

import pytest

from interactive_scrolling.integrations.coop import feed as fd


def test_rate_and_owner_travel_and_shape_the_expected_position() -> None:
    msg = fd.payload(3, "abcdefghijk", False, 10.0, rate=1.5, owner="Sam")
    assert msg["rate"] == 1.5 and msg["owner"] == "Sam"
    state = fd.parse(msg, 2, now=100.0)
    assert state is not None and state.rate == 1.5 and state.owner == "Sam"
    assert state.expected_position(102.0) == pytest.approx(13.0)  # 2 s at 1.5x
    paused = fd.parse(fd.payload(4, "abcdefghijk", True, 10.0, rate=2.0), 3, now=100.0)
    assert paused.expected_position(110.0) == 10.0


def test_messages_from_older_versions_default_to_normal_speed() -> None:
    old = {"type": "feed", "rev": 1, "video": "abcdefghijk", "paused": False, "t": 1.0}
    state = fd.parse(old, 0, now=0.0)
    assert state.rate == 1.0 and state.owner is None


@pytest.mark.parametrize("rate", [0.1, 3.0, True, "fast"])
def test_impossible_speeds_are_refused(rate) -> None:  # type: ignore[no-untyped-def]
    msg = {
        "type": "feed",
        "rev": 1,
        "video": "abcdefghijk",
        "paused": False,
        "t": 1.0,
        "rate": rate,
    }
    with pytest.raises(fd.FeedError):
        fd.parse(msg, 0, now=0.0)


def test_a_speed_change_is_sent_at_once() -> None:
    """The Host's change detection includes the speed (not only video and pause)."""
    from interactive_scrolling.actions.dispatcher import ActionDispatcher
    from interactive_scrolling.integrations.coop.session import CoopHost

    dispatcher = ActionDispatcher(None)
    host = CoopHost(dispatcher, "Sam", port=0, bind="127.0.0.1")
    sent: list[dict] = []
    host._send = sent.append  # type: ignore[method-assign]
    host._guest, host._approved = object(), True
    assert host.send_feed("abcdefghijk", False, 1.0, rate=1.0)
    assert not host.send_feed("abcdefghijk", False, 1.2, rate=1.0)  # nothing changed yet
    assert host.send_feed("abcdefghijk", False, 1.3, rate=1.5)
    assert sent[-1]["rate"] == 1.5 and sent[-1]["owner"] == "Sam"
    dispatcher.shutdown()
