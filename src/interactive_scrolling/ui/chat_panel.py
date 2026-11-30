"""Room text chat (Brief 015.2, M146): short plain-text lines inside the approved session.

* Plain text only: lines are shown in a list widget that never interprets markup or links.
* Kept in memory for the session only. Nothing is written to disk, nothing goes to a server,
  and the history is cleared when the session ends.
* No accounts: messages carry the session's names.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

MAX_CHARS = 300
MAX_LINES = 200


class ChatController(QObject):
    changed = Signal()
    _incoming = Signal(dict)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.lines: list[tuple[str, str, str]] = []
        """(time, who, text), newest last; memory only."""
        self.peer = ""
        self._send: Callable[[str], bool] | None = None
        self.active = False
        self._incoming.connect(self._receive)

    def sync_session(self, active: bool, peer: str | None, send) -> None:  # type: ignore[no-untyped-def]
        if active == self.active and (peer or "") == self.peer:
            return
        if not active:
            self.lines.clear()  # not retained after the session
        self.active, self.peer, self._send = active, peer or "", send if active else None
        self.changed.emit()

    def on_session_message(self, msg: dict) -> None:
        """A validated chat line (network thread)."""
        self._incoming.emit(msg)

    def _receive(self, msg: dict) -> None:
        if self.active:
            self._add(self.peer or "Friend", str(msg.get("text", "")))

    def send(self, text: str) -> str | None:
        text = " ".join(text.split())[:MAX_CHARS]  # one line; control characters removed
        if not text:
            return None
        send = self._send
        if not (self.active and send and send(text)):
            return "Not connected to your friend."
        self._add("You", text)
        return None

    def _add(self, who: str, text: str) -> None:
        self.lines.append((time.strftime("%H:%M"), who, text))
        del self.lines[:-MAX_LINES]
        self.changed.emit()


class ChatPanel(QWidget):
    def __init__(self, controller: ChatController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.c = controller
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 6, 0, 0)
        root.setSpacing(6)
        title = QLabel("Chat")
        title.setObjectName("sectionTitle")
        root.addWidget(title)
        self.list = QListWidget()
        self.list.setAccessibleName("Chat messages")
        self.list.setWordWrap(True)
        self.list.setMinimumHeight(90)
        self.list.setTextElideMode(Qt.TextElideMode.ElideNone)
        root.addWidget(self.list)
        row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setMaxLength(MAX_CHARS)
        self.entry.setPlaceholderText("Message your friend")
        self.entry.setAccessibleName("Chat message")
        self.entry.returnPressed.connect(self._send)
        self.send_button = QPushButton("Send")
        self.send_button.clicked.connect(self._send)
        row.addWidget(self.entry, 1)
        row.addWidget(self.send_button)
        root.addLayout(row)
        self.note = QLabel("Only for this session: nothing is saved.")
        self.note.setObjectName("dimHint")
        root.addWidget(self.note)
        controller.changed.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        self.setVisible(self.c.active)
        self.list.clear()  # at most MAX_LINES lines: a rebuild is cheap and always right
        for when, who, text in self.c.lines:
            self.list.addItem(QListWidgetItem(f"{when}  {who}: {text}"))  # plain text only
        self.list.scrollToBottom()

    def _send(self) -> None:
        error = self.c.send(self.entry.text())
        if error:
            self.note.setText(error)
        else:
            self.entry.clear()
            self.note.setText("Only for this session: nothing is saved.")
