"""Compact voice controls inside the Doomscroll Together panel (Brief 015, M121).

Shown only while a friend is approved in a session. Two separate switches, in order:
**Voice** (join the call and hear the friend) and **Microphone** (be heard; confirmed each
session). Then mute, friend mute, volume, devices, and a one-line status with speaking
indicators in text (not colour alone).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from interactive_scrolling.ui.voice_controller import VoiceController


class VoicePanel(QWidget):
    def __init__(self, controller: VoiceController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controller = controller
        self._confirmed_for: object = None
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 4, 0, 0)
        root.setSpacing(4)
        row = QHBoxLayout()
        self.voice_button = QPushButton("Voice: off")
        self.voice_button.setCheckable(True)
        self.voice_button.setAccessibleName("Voice call")
        self.voice_button.setToolTip("Join the voice call with your friend (you hear them)")
        self.voice_button.toggled.connect(self._voice_toggled)
        self.mic_button = QPushButton("Microphone: off")
        self.mic_button.setCheckable(True)
        self.mic_button.setAccessibleName("Microphone")
        self.mic_button.setToolTip("Let your friend hear you")
        self.mic_button.toggled.connect(self._mic_toggled)
        self.mute_button = QPushButton("Mute")
        self.mute_button.setCheckable(True)
        self.mute_button.setAccessibleName("Mute my microphone")
        self.mute_button.toggled.connect(self.controller.set_mute)
        for b in (self.voice_button, self.mic_button, self.mute_button):
            row.addWidget(b)
        row.addStretch(1)
        root.addLayout(row)
        row = QHBoxLayout()
        self.friend_button = QPushButton("Mute friend")
        self.friend_button.setCheckable(True)
        self.friend_button.setAccessibleName("Mute my friend")
        self.friend_button.toggled.connect(self.controller.set_friend_mute)
        self.volume = QSlider(Qt.Orientation.Horizontal)
        self.volume.setRange(0, 100)
        self.volume.setValue(100)
        self.volume.setFixedWidth(90)
        self.volume.setAccessibleName("Friend's volume")
        self.volume.setToolTip("Your friend's volume")
        self.volume.valueChanged.connect(lambda v: self.controller.set_volume(v / 100))
        self.devices_button = QPushButton("Devices")
        self.devices_button.setObjectName("linkButton")
        self.devices_button.setToolTip("Choose the microphone and the speaker for this call")
        self.devices_button.clicked.connect(self._devices_menu)
        row.addWidget(self.friend_button)
        row.addWidget(self.volume)
        row.addWidget(self.devices_button)
        row.addStretch(1)
        root.addLayout(row)
        row = QHBoxLayout()
        # Brief 015.2: what the microphone hears (level), push-to-talk, and a way back after a
        # lost connection.
        self.level = QProgressBar()
        self.level.setRange(0, 100)
        self.level.setTextVisible(False)
        self.level.setFixedHeight(6)
        self.level.setAccessibleName("Microphone level")
        self.ptt_box = QCheckBox("Push-to-talk")
        self.ptt_box.setToolTip("Your friend hears you only while you hold Hold to talk")
        self.ptt_box.toggled.connect(controller.push_to_talk)
        self.talk_button = QPushButton("Hold to talk")
        self.talk_button.setAccessibleName("Hold to talk")
        self.talk_button.pressed.connect(lambda: controller.talk(True))
        self.talk_button.released.connect(lambda: controller.talk(False))
        self.reconnect_button = QPushButton("Reconnect")
        self.reconnect_button.clicked.connect(self._reconnect)
        row.addWidget(self.level, 1)
        row.addWidget(self.ptt_box)
        row.addWidget(self.talk_button)
        row.addWidget(self.reconnect_button)
        root.addLayout(row)
        self.state = QLabel()
        self.state.setObjectName("dimHint")
        self.state.setWordWrap(True)
        self.state.setAccessibleName("Voice status")
        root.addWidget(self.state)
        controller.changed.connect(self.refresh)
        self.refresh()

    def refresh(self) -> None:
        c = self.controller
        self.setVisible(c.attached)
        for button, value in (
            (self.voice_button, c.voice_on),
            (self.mic_button, c.mic_on),
            (self.mute_button, c.muted),
            (self.friend_button, c.friend_muted),
        ):
            if button.isChecked() != value:
                button.blockSignals(True)
                button.setChecked(value)
                button.blockSignals(False)
        self.voice_button.setText("Voice: on" if c.voice_on else "Voice: off")
        self.mic_button.setText("Microphone: on" if c.mic_on else "Microphone: off")
        self.mic_button.setEnabled(c.voice_on)
        self.mute_button.setEnabled(c.mic_on)
        for w in (self.friend_button, self.volume, self.devices_button):
            w.setEnabled(c.voice_on)
        st = c.status or {}
        speaking = st.get("speaking") or {}
        local = ((st.get("levels") or {}).get("local") or 0.0) if c.mic_on else 0.0
        self.level.setValue(int(min(1.0, local * 4.0) * 100))  # RMS 0.25 fills the bar
        self.level.setEnabled(c.mic_on)
        self.ptt_box.setEnabled(c.voice_on)
        self.talk_button.setVisible(c.ptt)
        self.talk_button.setEnabled(c.mic_on and not c.muted)
        self.reconnect_button.setVisible(c.connection_lost)
        parts = []
        if c.voice_on and st.get("connection") == "connected":
            me = "muted" if c.muted else ("speaking" if speaking.get("local") else "quiet")
            parts.append(f"You: {me if c.mic_on else 'microphone off'}")
            friend = (
                "muted by you"
                if c.friend_muted
                else ("speaking" if speaking.get("remote") else "quiet")
            )
            parts.append(f"{c.peer}: {friend}")
        text = " · ".join(parts)
        self.state.setText(f"{c.message} {text}".strip())

    def _reconnect(self) -> None:
        error = self.controller.reconnect()
        if error:
            QMessageBox.information(self, "Voice", error)
        self.refresh()

    def _voice_toggled(self, on: bool) -> None:
        error = self.controller.set_voice(on)
        if error:
            QMessageBox.information(self, "Voice", error)
        self.refresh()

    def _mic_toggled(self, on: bool) -> None:
        c = self.controller
        if on and self._confirmed_for is not c.link:
            answer = QMessageBox.question(
                self,
                "Turn on your microphone?",
                f"{c.peer} will hear you until you turn the microphone off, turn voice off or "
                "the session ends. Only your microphone is sent (no YouTube or computer sound); "
                "nothing is recorded.",
            )
            if answer != QMessageBox.StandardButton.Yes:
                self.refresh()
                return
            self._confirmed_for = c.link  # asked once per session
        error = c.set_mic(on)
        if error:
            QMessageBox.information(self, "Microphone", error)
        self.refresh()

    def _devices_menu(self) -> None:
        menu = QMenu(self)
        mics = [d for d in self.controller.devices if d.get("kind") == "audioinput"]
        speakers = [d for d in self.controller.devices if d.get("kind") == "audiooutput"]
        if not mics and not speakers:
            action = menu.addAction("Devices appear after the microphone has been on once")
            action.setEnabled(False)
        for title, items, slot in (
            ("Microphone", mics, self.controller.set_microphone),
            ("Speaker", speakers, self.controller.set_speaker),
        ):
            if not items:
                continue
            menu.addSection(title)
            for d in items:
                device_id = str(d.get("id", ""))
                action = menu.addAction(d.get("label") or "Default")
                action.triggered.connect(lambda _c=False, i=device_id, f=slot: f(i))
        menu.exec(self.devices_button.mapToGlobal(self.devices_button.rect().bottomLeft()))
