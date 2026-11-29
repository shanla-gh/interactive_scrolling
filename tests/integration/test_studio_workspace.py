"""Doomscroll Studio workspace in the main window (Brief 012, M84/M85).

A real Co-op session over loopback; the friend is an in-process Guest whose camera is a
synthetic picture. One computer: not a two-computer test."""

from __future__ import annotations

import time

import numpy as np

from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.integrations.coop.session import CoopGuest
from interactive_scrolling.integrations.studio.media import ShareMode
from interactive_scrolling.integrations.studio.session import StudioMedia
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from tests.helpers import camera_factory, wait_until


def make_window(qtbot) -> MainWindow:  # type: ignore[no-untyped-def]
    window = MainWindow(
        AppSettings(), camera_factory=camera_factory(), tracker_factory=None,
        services=offline_services(),
    )  # fmt: skip
    qtbot.addWidget(window)
    window.resize(1366, 768)
    window.show()
    return window


def friend_joins(window: MainWindow) -> CoopGuest:
    code = window.services.host_coop("Host", 0, "127.0.0.1")
    host = window.services._coop_host  # type: ignore[attr-defined]
    guest = CoopGuest("Friend")
    guest.connect("127.0.0.1", host.port, code)
    assert wait_until(lambda: host.status().pending_approval)
    host.approve()
    assert wait_until(lambda: guest.approved)
    return guest


def test_studio_opens_only_with_an_approved_friend(qtbot) -> None:
    window = make_window(qtbot)
    assert not window.open_studio()
    assert window.body_stack.currentIndex() == 0


def test_studio_layout_moves_the_camera_and_short_and_keeps_the_stop_visible(qtbot) -> None:
    window = make_window(qtbot)
    guest = friend_joins(window)
    friend_media = StudioMedia()
    try:
        window.coop_panel.show_status(window.services.coop_status())
        assert window.coop_panel.studio_button.isVisibleTo(window.coop_panel)
        assert window.open_studio()
        ws = window.studio.workspace
        assert window.body_stack.currentWidget() is ws
        assert window.video.parentWidget() is ws.you.body
        assert window.preview.parentWidget() is ws.centre
        assert window.control_bar.disable_button.parentWidget() is ws.you.body
        assert not window._top_bar.isVisible()  # one header only
        assert window.start_button.isVisibleTo(window)  # the camera stays controllable
        # Left you, right the friend, the Short in the middle.
        assert [ws.splitter.widget(i) for i in range(3)] == [ws.you, ws.centre, ws.friend]
        # Nothing is shared until switched on; the friend's camera shows its state.
        window.studio.tick()
        assert window.studio.media.mode is ShareMode.OFF
        assert ws.remote_view.state in ("unavailable", "not shared")
        # The friend shares a synthetic camera picture.
        friend_media.set_mode(ShareMode.CAMERA)
        picture = np.zeros((360, 640, 3), dtype=np.uint8)
        picture[..., 2] = 200

        def friend_sends() -> bool:
            friend_media.reconcile(None, guest)
            window.studio.tick()
            if friend_media.peer is not None:
                friend_media.peer._last_offer = -1e9
                friend_media.peer.offer(picture)
            return ws.remote_view.state == "connected"

        assert wait_until(friend_sends, timeout_s=8)
        assert ws.remote_view.image is not None
        # Brief 013 (M98): the picture is redrawn as frames arrive, not on the 100 ms tick.
        shown = window.studio.remote_frames_shown
        start = time.monotonic()
        while time.monotonic() - start < 1.0:
            friend_media.peer.offer(picture)  # rate-limited to MAX_FPS by the sender
            qtbot.wait(15)
        assert window.studio.remote_frames_shown - shown >= 15  # 10 at most before
        # Collapsing the friend's panel is local: their sharing state is unchanged.
        ws.friend.set_collapsed(True)
        assert not ws.friend.body.isVisible()
        assert window.studio.media.peer.remote.sharing  # type: ignore[union-attr]
        ws.friend.set_collapsed(False)
        # Hiding the friend's camera here keeps it shared on their side.
        ws.hide_remote.setChecked(True)
        assert ws.remote_view.hidden_locally
        # My camera: switched on with a mode; leaving the Studio view switches it off.
        ws.share_box.setChecked(True)
        assert window.studio.media.mode is ShareMode.CAMERA
        window.studio.close()
        assert window.studio.media.mode is ShareMode.OFF
        assert window.body_stack.currentIndex() == 0
        assert window.video.parentWidget() is window._left_panel
        assert window.preview.parentWidget() is window.cinema
        assert window._top_bar.isVisible()
        assert window.start_button.parentWidget() is window._top_bar
    finally:
        friend_media.stop("test end")
        guest.disconnect()
        window.services.end_coop()


def test_activity_bar_shows_successful_shared_actions_only(qtbot) -> None:
    window = make_window(qtbot)
    guest = friend_joins(window)
    try:
        assert window.open_studio()
        window.studio.tick()
        ws = window.studio.workspace
        assert ws.activity["shared"].text() == "0"
        assert ws.activity["last"].text() == "—"
        assert ws.activity["time"].text().count(":") >= 1
    finally:
        guest.disconnect()
        window.services.end_coop()
