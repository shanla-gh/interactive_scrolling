"""The Guest's Shared Feed window (Brief 013, M97; WebView2 backend Brief 014).

Follows the Host's play / pause / position and plays the Short **from YouTube** in the
official player. Backends, in order of preference:

* Microsoft Edge WebView2 (``WebView2Player``): the player runs in its own process and window
  (WebView2 cannot share the Qt main thread); this window shows the state and the controls.
* Qt WebEngine (``EmbeddedPlayer``), when installed (development installs; not packaged).
* Neither: the Guest is told to keep using screen sharing.

Nothing is drawn over the player. Closing this window stops the player (and ends its process).
"""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from interactive_scrolling.ui import webview2_player
from interactive_scrolling.ui.embedded_player import EmbeddedPlayer, webengine_available

POLL_MS = 400


def choose_backend() -> str:
    if webview2_player.available():
        return "webview2"
    if webengine_available():
        return "webengine"
    return "none"


class SharedFeedWindow(QWidget):
    def __init__(self, services, parent: QWidget | None = None, backend: str | None = None) -> None:  # type: ignore[no-untyped-def]
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("Shared Feed")
        self.services = services
        self.backend = backend or choose_backend()
        lay = QVBoxLayout(self)
        self.status = QLabel("")
        self.status.setObjectName("hint")
        self.status.setWordWrap(True)
        if self.backend == "webview2":
            self.player = webview2_player.WebView2Player(self)
            note = QLabel(
                "The Short plays from YouTube in its own player window (Microsoft Edge "
                "WebView2). It follows your friend's Short, pause and position."
            )
            note.setWordWrap(True)
            lay.addWidget(note)
            self.resize(420, 160)
        else:
            self.player = EmbeddedPlayer(self)
            lay.addWidget(self.player, 1)
            self.resize(420, 800)
            if self.backend == "none":
                self.status.setText(
                    "The YouTube player is not available on this computer (Microsoft Edge "
                    "WebView2 Runtime missing); watch the Host's Short in your screen-sharing app."
                )
        lay.addWidget(self.status)
        self.player.changed.connect(self._show_state)
        self._rev = -1
        self._timer = QTimer(self)
        self._timer.setInterval(POLL_MS)
        self._timer.timeout.connect(self.refresh)

    def showEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().showEvent(event)
        self._timer.start()
        self.refresh()

    def closeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self._timer.stop()
        self.player.stop("")
        self.player.shutdown()
        self._rev = -1
        super().closeEvent(event)

    def refresh(self) -> None:
        feed = self.services.shared_feed()
        if feed is None:
            if self._rev != -2:
                self.player.stop("Your friend is not sharing a Short right now.")
                self._show_state("waiting for your friend to share a Short")
                self._rev = -2
            return
        if not self.isVisible() or self.isMinimized():
            return  # never start playback from a window nobody can see
        if feed.rev == self._rev and feed.paused:
            return
        self._rev = feed.rev
        # The Guest session's clock (wall time) stamped the message when it arrived.
        self.player.follow(feed.video, feed.paused, feed.expected_position(time.time()), feed.rate)

    def _show_state(self, text: str) -> None:
        self.status.setText(f"Played from YouTube in the official player · {text}")
