"""The Guest's Shared Feed window (Brief 013, M97).

Shows the Short the Host shares in the official YouTube player (``EmbeddedPlayer``) and
follows the Host's play / pause / position. Nothing is drawn over the player; the status
line sits below it. Closing the window stops the player.
"""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from interactive_scrolling.ui.embedded_player import EmbeddedPlayer

POLL_MS = 400


class SharedFeedWindow(QWidget):
    def __init__(self, services, parent: QWidget | None = None) -> None:  # type: ignore[no-untyped-def]
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("Shared Feed")
        self.services = services
        lay = QVBoxLayout(self)
        self.player = EmbeddedPlayer(self)
        lay.addWidget(self.player, 1)
        self.status = QLabel("")
        self.status.setObjectName("hint")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.player.changed.connect(self._show_state)
        self.resize(420, 800)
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
        self._rev = -1
        super().closeEvent(event)

    def refresh(self) -> None:
        feed = self.services.shared_feed()
        if feed is None:
            if self._rev != -2:
                self.player.stop("Your friend is not sharing a Short right now.")
                self._rev = -2
            return
        if not self.isVisible() or self.isMinimized():
            return  # never start playback in a window nobody can see
        if feed.rev == self._rev and feed.paused:
            return
        self._rev = feed.rev
        # The Guest session's clock (wall time) stamped the message when it arrived.
        self.player.follow(feed.video, feed.paused, feed.expected_position(time.time()))

    def _show_state(self, text: str) -> None:
        self.status.setText(f"Played from YouTube in the official player · {text}")
