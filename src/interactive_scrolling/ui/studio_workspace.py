"""Doomscroll Studio workspace (Brief 012, M84): the Director-approved multiplayer layout.

::

    +------------------------------------------------------------+
    | Doomscroll Studio | Connected | Theme | Settings | Leave     |
    +----------------+--------------------------+----------------+
    |      YOU       |      SHARED SHORT        |     FRIEND     |
    |  Your webcam   |          9:16            | Friend webcam  |
    | Camera state   |                          | Camera state   |
    | Gesture state  |                          | Gaze status    |
    | Local controls |                          | Permissions    |
    +----------------+--------------------------+----------------+
    | Session time | Shared activity | You | Friend | Last action |
    +------------------------------------------------------------+
    | Diagnostics                         FPS | Gaze | Network    |
    +------------------------------------------------------------+

The two participants sit on opposite sides and the shared Short stays the centre. The window's
own camera view and Short preview are *moved* into this workspace while it is open (no second
camera worker, no second preview), and back when it closes. The emergency stop stays visible.

Collapsing a participant panel is a local presentation choice: it never changes what is shared.
"""

from __future__ import annotations

from typing import ClassVar

import numpy as np
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from interactive_scrolling.integrations.studio.media import ShareMode
from interactive_scrolling.ui import theme
from interactive_scrolling.ui.sliding_toggle import theme_toggle

PANEL_MIN = 220
PANEL_COLLAPSED = 44
SHARE_CHOICES = (
    ShareMode.CAMERA,
    ShareMode.BACKGROUND_REMOVED,
    ShareMode.SKELETON,
)


def _label(text: str = "", name: str = "dimHint", wrap: bool = True) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(wrap)
    label.setTextFormat(Qt.TextFormat.PlainText)
    return label


class RemoteCameraView(QWidget):
    """The friend's shared picture (aspect kept, letterboxed) or a plain state message."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.image: QImage | None = None
        self.state = "unavailable"
        self.hidden_locally = False
        self.setMinimumHeight(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    MESSAGES: ClassVar[dict[str, str]] = {
        "unavailable": "Your friend's camera is not connected",
        "not shared": "Your friend is not sharing their camera",
        "reconnecting": "Reconnecting to your friend's camera...",
        "hidden": "Hidden on this computer (your friend still shares)",
        "insecure": "Camera sharing needs an encrypted private network",
    }

    def set_frame(self, state: str, image: np.ndarray | None) -> None:
        self.state = state
        if image is None:
            self.image = None
        else:
            h, w = image.shape[:2]
            self.image = QImage(image.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
        self.update()

    def heightForWidth(self, width: int) -> int:
        return int(width * 9 / 16)

    def hasHeightForWidth(self) -> bool:
        return True

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        t = theme.tokens()
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(t.media_bg))
        state = "hidden" if self.hidden_locally else self.state
        if self.image is not None and state in ("connected", "reconnecting"):
            iw, ih = self.image.width(), self.image.height()
            scale = min(self.width() / iw, self.height() / ih)
            w, h = iw * scale, ih * scale
            target = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
            painter.drawImage(target, self.image)
            if state == "reconnecting":
                painter.fillRect(target, QColor(0, 0, 0, 120))
        if state != "connected":
            painter.setPen(QColor(220, 222, 226))
            painter.drawText(
                QRectF(self.rect()).adjusted(12, 12, -12, -12),
                int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap),
                self.MESSAGES.get(state, state),
            )
        painter.end()


class ParticipantPanel(QFrame):
    """One participant: title, camera area, status lines, compact controls; collapsible."""

    collapsed_changed = Signal(bool)

    def __init__(self, title: str, side: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("studioPanel")
        self.side = side
        self.collapsed = False
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(6)
        header = QHBoxLayout()
        self.title = QLabel(title)
        self.title.setObjectName("sectionTitle")
        self.collapse_button = QPushButton("<" if side == "left" else ">")
        self.collapse_button.setObjectName("flatButton")
        self.collapse_button.setFixedWidth(28)
        self.collapse_button.setToolTip("Collapse this panel (only on this computer)")
        self.collapse_button.clicked.connect(lambda: self.set_collapsed(not self.collapsed))
        if side == "left":
            header.addWidget(self.title)
            header.addStretch(1)
            header.addWidget(self.collapse_button)
        else:
            header.addWidget(self.collapse_button)
            header.addStretch(1)
            header.addWidget(self.title)
        root.addLayout(header)
        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(0, 0, 0, 0)
        self.body_layout.setSpacing(6)
        root.addWidget(self.body, 1)
        self.setMinimumWidth(PANEL_MIN)

    def add_status(self, caption: str) -> QLabel:
        row = QHBoxLayout()
        name = _label(caption, "dimHint", wrap=False)
        value = _label("—", "sectionValue")
        row.addWidget(name)
        row.addWidget(value, 1)
        self.body_layout.addLayout(row)
        return value

    def set_collapsed(self, collapsed: bool) -> None:
        self.collapsed = collapsed
        self.body.setVisible(not collapsed)
        self.title.setVisible(not collapsed)
        if collapsed:
            self.setMinimumWidth(PANEL_COLLAPSED)
            self.setMaximumWidth(PANEL_COLLAPSED)
            self.collapse_button.setText(">" if self.side == "left" else "<")
            self.collapse_button.setToolTip("Show this panel again")
        else:
            self.setMinimumWidth(PANEL_MIN)
            self.setMaximumWidth(16777215)
            self.collapse_button.setText("<" if self.side == "left" else ">")
            self.collapse_button.setToolTip("Collapse this panel (only on this computer)")
        self.collapsed_changed.emit(collapsed)


class StudioWorkspace(QWidget):
    leave_studio_requested = Signal()
    leave_session_requested = Signal()
    settings_requested = Signal()
    share_mode_changed = Signal(object)
    """A ``ShareMode`` chosen by this participant."""
    gaze_share_changed = Signal(bool)
    shared_control_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("studioWorkspace")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- header
        header = QFrame()
        header.setObjectName("topBar")
        row = QHBoxLayout(header)
        row.setContentsMargins(16, 8, 16, 8)
        title = QLabel("Doomscroll Studio")
        title.setObjectName("appTitle")
        row.addWidget(title)
        row.addSpacing(12)
        self.connection = _label("", "cameraStatus", wrap=False)
        row.addWidget(self.connection)
        row.addStretch(1)
        self.theme_control = theme_toggle()
        row.addWidget(self.theme_control)
        self.settings_button = QPushButton("Settings")
        self.settings_button.clicked.connect(self.settings_requested)
        row.addWidget(self.settings_button)
        self.header_row = row
        """The window's camera start / stop button is placed here while the Studio is open."""
        self.solo_button = QPushButton("Solo view")
        self.solo_button.setToolTip("Back to the normal window; the session continues")
        self.solo_button.clicked.connect(self.leave_studio_requested)
        row.addWidget(self.solo_button)
        self.leave_button = QPushButton("Leave")
        self.leave_button.setObjectName("dangerButton")
        self.leave_button.setToolTip("End or leave the Doomscroll Together session")
        self.leave_button.clicked.connect(self.leave_session_requested)
        row.addWidget(self.leave_button)
        root.addWidget(header)

        # ---- participants and the Short
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.you = ParticipantPanel("YOU", "left")
        self.camera_slot = QVBoxLayout()
        self.you.body_layout.addLayout(self.camera_slot)
        self.you_camera = self.you.add_status("Camera")
        self.you_sharing = self.you.add_status("Sharing")
        self.you_gesture = self.you.add_status("Gestures")
        self.share_box = QCheckBox("Share my camera with my friend")
        self.share_box.setToolTip("Off until you switch it on; joining never sends your camera")
        self.share_mode = QComboBox()
        self.share_mode.setAccessibleName("What to share from my camera")
        for mode in SHARE_CHOICES:
            self.share_mode.addItem(mode.label, mode)
        self.share_mode.setEnabled(False)
        self.share_box.toggled.connect(self._share_changed)
        self.share_mode.currentIndexChanged.connect(lambda _: self._share_changed())
        self.gaze_box = QCheckBox("Share where I look (experimental)")
        self.gaze_box.toggled.connect(self.gaze_share_changed)
        self.you.body_layout.addWidget(self.share_box)
        self.you.body_layout.addWidget(self.share_mode)
        self.you.body_layout.addWidget(self.gaze_box)
        self.stop_slot = QVBoxLayout()
        self.you.body_layout.addStretch(1)
        self.you.body_layout.addLayout(self.stop_slot)

        self.centre = QWidget()
        self.centre.setObjectName("cinema")
        self.short_slot = QVBoxLayout(self.centre)
        self.short_slot.setContentsMargins(16, 12, 16, 8)
        self.short_label = _label("Shared Short", "dimHint", wrap=True)
        self.short_label.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.short_slot.addWidget(self.short_label)

        self.friend = ParticipantPanel("FRIEND", "right")
        self.remote_view = RemoteCameraView()
        self.friend.body_layout.addWidget(self.remote_view)
        self.friend_camera = self.friend.add_status("Camera")
        self.friend_gaze = self.friend.add_status("Gaze")
        self.friend_permissions = self.friend.add_status("Control")
        self.hide_remote = QCheckBox("Hide my friend's camera here")
        self.hide_remote.toggled.connect(self._hide_remote)
        self.friend.body_layout.addWidget(self.hide_remote)
        self.shared_control = QCheckBox("My friend can control the feed")
        self.shared_control.setChecked(True)
        self.shared_control.toggled.connect(self.shared_control_changed)
        self.friend.body_layout.addWidget(self.shared_control)
        self.friend.body_layout.addStretch(1)

        self.splitter.addWidget(self.you)
        self.splitter.addWidget(self.centre)
        self.splitter.addWidget(self.friend)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setStretchFactor(2, 0)
        root.addWidget(self.splitter, 1)

        # ---- activity bar (recognized gestures are not actions: successes only)
        bar = QFrame()
        bar.setObjectName("studioActivity")
        row = QHBoxLayout(bar)
        row.setContentsMargins(16, 6, 16, 6)
        row.setSpacing(18)
        self.activity: dict[str, QLabel] = {}
        for key, caption in (
            ("time", "Session"),
            ("shared", "Shared actions"),
            ("you", "You"),
            ("friend", "Friend"),
            ("last", "Last action"),
        ):
            cell = QHBoxLayout()
            cell.addWidget(_label(caption, "dimHint", wrap=False))
            value = _label("—", "sectionValue", wrap=False)
            cell.addWidget(value)
            row.addLayout(cell)
            self.activity[key] = value
        row.addStretch(1)
        root.addWidget(bar)

        # ---- diagnostics strip
        diag = QFrame()
        diag.setObjectName("studioDiagnostics")
        row = QHBoxLayout(diag)
        row.setContentsMargins(16, 4, 16, 6)
        row.addWidget(_label("Diagnostics", "dimHint", wrap=False))
        row.addStretch(1)
        self.diag_fps = _label("FPS —", "dimHint", wrap=False)
        self.diag_gaze = _label("Gaze —", "dimHint", wrap=False)
        self.diag_network = _label("Network —", "dimHint", wrap=False)
        for w in (self.diag_fps, self.diag_gaze, self.diag_network):
            row.addWidget(w)
            row.addSpacing(16)
        root.addWidget(diag)

    # ------------------------------------------------------------------ local choices

    def selected_mode(self) -> ShareMode:
        if not self.share_box.isChecked():
            return ShareMode.OFF
        mode = self.share_mode.currentData()
        return mode if isinstance(mode, ShareMode) else ShareMode.OFF

    def _share_changed(self, *_: object) -> None:
        self.share_mode.setEnabled(self.share_box.isChecked())
        self.share_mode_changed.emit(self.selected_mode())

    def _hide_remote(self, hidden: bool) -> None:
        self.remote_view.hidden_locally = hidden
        self.remote_view.update()

    # ------------------------------------------------------------------ updates

    def show_activity(self, values: dict[str, str]) -> None:
        for key, text in values.items():
            if key in self.activity:
                self.activity[key].setText(text)

    def show_diagnostics(self, fps: str, gaze: str, network: str) -> None:
        self.diag_fps.setText(fps)
        self.diag_gaze.setText(gaze)
        self.diag_network.setText(network)
