"""Watch Studio workspace panel (Brief 015.2, M144): queue, playback and the player window.

The video plays in the official YouTube player in its own 16:9 window (WebView2): the app
never draws over it and never captures it. This panel holds what the app owns - the shared
queue, playback controls and the session's permissions.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from interactive_scrolling.actions.types import ActionType
from interactive_scrolling.watch.controller import WatchController
from interactive_scrolling.watch.queue import video_id_of


class WatchPanel(QWidget):
    def __init__(self, controller: WatchController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("watchPanel")
        self.c = controller
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 18, 24, 18)
        root.setSpacing(10)
        title = QLabel("Watch together")
        title.setObjectName("settingsPageTitle")
        root.addWidget(title)
        note = QLabel(
            "Videos play from YouTube in the official player, in its own window; each of you "
            "plays them on your own computer, and only the queue and play / pause / position "
            "are shared. Development feature: the app has no YouTube app identity yet."
        )
        note.setObjectName("hint")
        note.setWordWrap(True)
        root.addWidget(note)
        # Now playing: what is on, and the transport controls (Play / pause is primary).
        card = QFrame()
        card.setObjectName("watchNowPlaying")
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(8)
        head = QLabel("Now playing")
        head.setObjectName("sectionTitle")
        box.addWidget(head)
        self.now = QLabel()
        self.now.setObjectName("watchNow")
        self.now.setAccessibleName("Now playing")
        box.addWidget(self.now)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.buttons: dict[str, QPushButton] = {}
        self.transport: list[QPushButton] = []
        self._transport_row = row
        for text, action, icon_name in (
            ("Previous", ActionType.WATCH_PREVIOUS, "previous"),
            ("Back 10 s", ActionType.WATCH_SEEK_BACK, "back"),
            ("Play / pause", ActionType.WATCH_TOGGLE_PLAYBACK, "play_pause"),
            ("Forward 10 s", ActionType.WATCH_SEEK_FORWARD, "forward"),
            ("Next", ActionType.WATCH_NEXT, "next"),
        ):
            b = QPushButton(text)
            b.setAccessibleName(text)
            b.setProperty("iconName", icon_name)
            b.setMinimumWidth(40)  # may shrink to its icon; _fit then hides the text
            self.transport.append(b)
            if action is ActionType.WATCH_TOGGLE_PLAYBACK:
                b.setObjectName("primaryButton")
            b.clicked.connect(lambda _c=False, a=action: self._control(a))
            row.addWidget(b)
            self.buttons[text] = b
        row.addStretch(1)
        box.addLayout(row)
        self.state = QLabel()
        self.state.setObjectName("dimHint")
        self.state.setWordWrap(True)
        self.state.setAccessibleName("Watch status")
        box.addWidget(self.state)
        root.addWidget(card)
        # Queue: add, list, manage.
        row = QHBoxLayout()
        head = QLabel("Queue")
        head.setObjectName("sectionTitle")
        row.addWidget(head)
        row.addStretch(1)
        self.mode = QComboBox()
        self.mode.addItem("Queue mode", "queue")
        self.mode.addItem("Single video", "single")
        self.mode.setToolTip(
            "Queue mode: up / down gestures change the queued video. "
            "Single video: up / down do nothing."
        )
        self.mode.setAccessibleName("Watch mode")
        self.mode.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.mode.setMinimumContentsLength(12)
        self.mode.currentIndexChanged.connect(
            lambda _i: self.c.set_mode(str(self.mode.currentData()))
        )
        row.addWidget(self.mode)
        root.addLayout(row)
        row = QHBoxLayout()
        self.link = QLineEdit()
        self.link.setPlaceholderText("Paste a YouTube link or video id")
        self.link.setAccessibleName("YouTube link to add")
        self.link.returnPressed.connect(self._add)
        add = QPushButton("Add to queue")
        add.clicked.connect(self._add)
        row.addWidget(self.link, 1)
        row.addWidget(add)
        root.addLayout(row)
        self.list = QListWidget()
        self.list.setAccessibleName("Queue")
        self.list.setMinimumHeight(110)
        root.addWidget(self.list, 1)
        row = QHBoxLayout()
        for text, slot in (
            ("Up", lambda: self._move(-1)),
            ("Down", lambda: self._move(1)),
            ("Remove", self._remove),
        ):
            b = QPushButton(text)
            b.setObjectName("flatButton")
            b.clicked.connect(slot)
            row.addWidget(b)
            self.buttons[text] = b
        row.addStretch(1)
        root.addLayout(row)
        self.manage = QCheckBox("My friend can remove entries and reorder the queue")
        self.manage.toggled.connect(self.c.set_guest_manage)
        root.addWidget(self.manage)
        gestures = QLabel(
            "Gestures here: right / left seek 10 s, open palm plays or pauses, and in queue "
            "mode up / down change the video. Half-heart does nothing in Watch."
        )
        gestures.setObjectName("dimHint")
        gestures.setWordWrap(True)
        root.addWidget(gestures)
        controller.changed.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        c = self.c
        current_id = (
            self.list.currentItem().data(Qt.ItemDataRole.UserRole)
            if self.list.currentItem()
            else None
        )
        self.list.clear()
        for i, e in enumerate(c.entries):
            mark = "▶ " if i == c.current else ("" if i > c.current else "✓ ")
            item = QListWidgetItem(f"{mark}{e.video}  (added by {e.added_by})")
            item.setData(Qt.ItemDataRole.UserRole, e.id)
            self.list.addItem(item)
            if e.id == current_id:
                self.list.setCurrentItem(item)
        host = c.role != "guest"
        self.mode.setEnabled(host)
        self.manage.setVisible(c.role == "host")
        self.buttons["Up"].setEnabled(host)
        self.buttons["Down"].setEnabled(host)
        queue = c.mode == "queue"
        self.buttons["Previous"].setEnabled(queue)
        self.buttons["Next"].setEnabled(queue)
        who = {
            "solo": "Solo",
            "host": f"You host; {c.peer or 'your friend'} follows",
            "guest": f"{c.peer or 'The Host'} hosts; you follow",
        }[c.role]
        if c.video:
            self.now.setText(f"{c.video}  ·  {'paused' if c.paused else 'playing'}")
        else:
            self.now.setText("Nothing yet. Add a video below.")
        message = "" if c.message.startswith("Playing ") else f" {c.message}"
        self.state.setText(f"{who}.{message}")

    def apply_theme(self, text: str, on_accent: str) -> None:
        from interactive_scrolling.ui import icons

        for b in self.transport:
            primary = b.objectName() == "primaryButton"
            b.setIcon(icons.icon(str(b.property("iconName")), on_accent if primary else text))
        self._fit()

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        """UI 2.0: icon-only transport buttons when the panel is narrow (never cut words)."""
        from interactive_scrolling.ui.responsive import fit_row

        fit_row(self._transport_row, self.width() - 2 * 24 - 2 * 16, [([], self.transport)])

    def _selected_id(self) -> str | None:
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _add(self) -> None:
        video = video_id_of(self.link.text())
        if video is None:
            QMessageBox.information(self, "Watch", "That is not a YouTube link or video id.")
            return
        error = self.c.add(video)
        if error:
            QMessageBox.information(self, "Watch", error)
        else:
            self.link.clear()

    def _remove(self) -> None:
        entry = self._selected_id()
        if entry:
            error = self.c.remove(entry)
            if error:
                QMessageBox.information(self, "Watch", error)

    def _move(self, step: int) -> None:
        entry = self._selected_id()
        if entry:
            index = [e.id for e in self.c.entries].index(entry)
            error = self.c.move(entry, index + step)
            if error:
                QMessageBox.information(self, "Watch", error)

    def _control(self, action: ActionType) -> None:
        result = self.c.control(action, "button")
        if result.status.value not in ("succeeded", "no change"):
            self.c.message = result.reason
            self.refresh()
