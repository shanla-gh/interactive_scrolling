"""Brief 013 (M97): the Shared Feed sends only which Short plays; the Guest plays it from YouTube.

Real Host and Guest over loopback. The official player itself is exercised by
scripts/prototype_embedded_player_013.py (needs the network); here it is replaced where noted.
"""

from __future__ import annotations

import pytest

from interactive_scrolling.integrations.coop import feed as fd
from interactive_scrolling.integrations.coop.session import CoopStatus
from interactive_scrolling.ui import embedded_player
from interactive_scrolling.ui.together import TogetherPanel
from tests.helpers import wait_until
from tests.integration.test_coop import join, pair  # noqa: F401 - fixture

VIDEO = "abcdefghijk"


def test_payload_and_parse_validate_and_order() -> None:
    msg = fd.payload(3, VIDEO, False, 4.567)
    assert msg == {"type": "feed", "rev": 3, "video": VIDEO, "paused": False, "t": 4.57}
    state = fd.parse(msg, last_rev=2, now=100.0)
    assert state is not None and state.video == VIDEO
    assert state.expected_position(101.5) == pytest.approx(6.07)
    assert fd.parse(msg, last_rev=3, now=100.0) is None  # an older or repeated message
    assert fd.parse(fd.payload(4, None, True, None), 3, 0.0).t == -1.0
    for bad in (
        {**msg, "video": "x" * 12},
        {**msg, "video": "<script>ab"},
        {**msg, "rev": True},
        {**msg, "paused": "no"},
        {**msg, "t": 1e9},
        {**msg, "t": "3"},
    ):
        with pytest.raises(fd.FeedError):
            fd.parse(bad, -1, 0.0)
    with pytest.raises(fd.FeedError):
        fd.payload(1, "javascript:", False, 0.0)


def test_host_shares_the_short_only_when_switched_on(pair) -> None:  # noqa: F811
    host, guest, code, _browser, _hd, guest_dispatcher = pair
    join(host, guest, code, guest_dispatcher)
    assert guest.feed is None and not guest.status().feed_shared
    assert host.send_feed(VIDEO, False, 2.0)
    assert wait_until(lambda: guest.feed is not None and guest.feed.video == VIDEO)
    assert guest.status().feed_shared
    assert not host.send_feed(VIDEO, False, 2.1)  # unchanged and within the heartbeat
    assert host.send_feed(VIDEO, True, 2.2)  # paused: a change
    assert wait_until(lambda: guest.feed.paused)
    assert host.send_feed(None, True, None, force=True)  # the Host stops sharing
    assert wait_until(lambda: guest.feed.video is None)
    assert not guest.status().feed_shared


def test_nothing_is_sent_before_the_guest_is_let_in(pair) -> None:  # noqa: F811
    host, guest, code, _browser, _hd, guest_dispatcher = pair
    join(host, guest, code, guest_dispatcher, approve=False)
    assert not host.send_feed(VIDEO, False, 0.0)


def test_services_publish_only_with_the_hosts_agreement() -> None:
    from interactive_scrolling.services import offline_services

    services = offline_services()
    sent: list[tuple] = []

    class FakeHost:
        active = True

        def send_feed(self, video, paused, position, force=False, rate=None):  # type: ignore[no-untyped-def]
            sent.append((video, paused, position, force))
            return True

    services._coop_host = FakeHost()  # type: ignore[attr-defined]

    class Status:
        feed = (VIDEO, False, 1.5)

    assert not services.publish_feed(Status())  # off by default
    services.set_feed_sharing(True)
    assert services.publish_feed(Status())
    assert sent[-1] == (VIDEO, False, 1.5, False)
    services.set_feed_sharing(False)
    assert sent[-1] == (None, True, None, True)  # switching off stops the Guest's player


def test_panel_controls(qtbot) -> None:  # type: ignore[no-untyped-def]
    panel = TogetherPanel()
    qtbot.addWidget(panel)
    panel.show()
    panel.show_status(CoopStatus(role="host", state="", peer="Bo", approved=True))
    assert panel.share_feed.isVisible() and not panel.share_feed.isChecked()
    panel.show_status(CoopStatus(role="guest", state="", peer="Al", approved=True))
    assert not panel.watch_button.isVisible()
    panel.show_status(
        CoopStatus(role="guest", state="", peer="Al", approved=True, feed_shared=True)
    )
    assert panel.watch_button.isVisible()
    assert "from YouTube" in panel.guest_hint.text()


def test_player_without_webengine_says_so(qtbot, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(embedded_player, "webengine_available", lambda: False)
    player = embedded_player.EmbeddedPlayer()
    qtbot.addWidget(player)
    player.follow(VIDEO, False, 0.0)
    assert player.view is None
    assert "screen-sharing" in player.message.text()


def test_player_follows_the_host(qtbot, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """The commands the widget gives the official player (the page is not loaded)."""
    monkeypatch.setattr(embedded_player, "webengine_available", lambda: True)
    player = embedded_player.EmbeddedPlayer()
    qtbot.addWidget(player)
    scripts: list[str] = []
    player._ensure_view = lambda: True  # type: ignore[method-assign]
    player._js = lambda code, callback=None: scripts.append(code)  # type: ignore[method-assign]
    player.follow(VIDEO, False, 3.0)
    assert any(f"cmd('load', '{VIDEO}')" in s for s in scripts)
    assert "cmd('play')" in scripts
    player.position = 10.0  # the Guest drifted
    scripts.clear()
    player.follow(VIDEO, True, 3.0)
    assert "cmd('pause')" in scripts and "cmd('seek', 3.0)" in scripts
    assert player.seeks == 1
    player.position = 3.5
    scripts.clear()
    player.follow(VIDEO, True, 3.0)  # within the tolerance: no seek
    assert not any("seek" in s for s in scripts)
    player._on_state('{"ready": true, "state": 2, "error": 150, "time": 3}')
    assert player.state == "unavailable" and "does not allow" in (player.error or "")
    player.follow(None, True, None)
    assert player.video is None and "not sharing" in player.message.text()
    player._on_state('{"ready": true, "state": 5, "error": null, "time": 0}')
    assert player.state == "idle"  # a stopped player stays stopped


def test_the_extension_reports_the_playback_position() -> None:
    from interactive_scrolling.integrations.youtube import protocol

    shorts = {"tab_id": 1, "is_shorts": True, "visible": True, "has_video": True}
    assert protocol._parse_shorts({**shorts, "position": 3.4}).position == 3.4
    for bad in (-1, "3", True, float("nan"), 1e9):
        assert protocol._parse_shorts({**shorts, "position": bad}).position is None
