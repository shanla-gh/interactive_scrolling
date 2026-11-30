"""Voice in Doomscroll Together (Brief 015, M121): the session, the link and the voice process.

Rules (Brief 015 CP 121):
* nothing happens when someone joins a session: voice is turned on by each person, and the
  microphone is a second, explicit switch with its own confirmation;
* the microphone stops at once when it is switched off, when either person turns voice off,
  when the session ends and when the app closes;
* signalling travels inside the encrypted, authenticated session; the audio itself is WebRTC
  (DTLS-SRTP) on the private network, with no third-party server;
* only the microphone track is sent: no YouTube or system audio; nothing is recorded.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal

from interactive_scrolling.voice.link import VoiceLink, VoiceLinkError

log = logging.getLogger(__name__)


class VoiceController(QObject):
    changed = Signal()
    _incoming = Signal(dict)

    def __init__(self, process_factory: Callable[[], object] | None = None, parent=None) -> None:  # type: ignore[no-untyped-def]
        super().__init__(parent)
        if process_factory is None:
            from interactive_scrolling.voice.client import VoiceProcess

            process_factory = VoiceProcess
        self._factory = process_factory
        self.process = None
        self.link: VoiceLink | None = None
        self._send: Callable[[dict], bool] | None = None
        self._lock = threading.Lock()
        self.voice_on = False
        self.mic_on = False
        self.muted = False
        self.friend_muted = False
        self.ptt = False
        self.volume = 1.0
        self.status: dict = {}
        self.devices: list[dict] = []
        self.mic_device = ""
        self.message = ""
        self.peer = ""
        self._connection: str | None = None
        self._incoming.connect(self._on_incoming)

    # ------------------------------------------------------------------ session

    @property
    def attached(self) -> bool:
        return self.link is not None

    @property
    def available(self) -> bool:
        from interactive_scrolling.ui.webview2_player import available

        return available()

    def sync_session(self, role: str, approved: bool, peer: str | None, send) -> None:  # type: ignore[no-untyped-def]
        """Called with the session state (UI thread). Attaches to an approved session; any
        change of session (ended, other friend, role) ends voice completely."""
        live = role in ("host", "guest") and approved and send is not None
        key = (role, peer or "")
        if live and (not self.attached or key != getattr(self, "_key", None)):
            self.detach("new session")
            self.link = VoiceLink(is_host=role == "host")
            self._send = send
            self._key = key
            self.peer = peer or "your friend"
            self.message = ""
            self.changed.emit()
        elif not live and self.attached:
            self.detach("the session ended")

    def on_session_message(self, msg: dict) -> None:
        """A validated voice message from the friend (network thread)."""
        self._incoming.emit(msg)

    def detach(self, reason: str) -> None:
        was = self.attached or self.process is not None
        self.mic_on = False
        self.voice_on = False
        self.link = None
        self._send = None
        self.status = {}
        process, self.process = self.process, None
        if process is not None:
            process.shutdown()  # leaves the call and releases the microphone
        if was:
            self.message = f"Voice ended: {reason}." if reason else ""
            log.info("Voice ended (%s)", reason)
            self.changed.emit()

    # ------------------------------------------------------------------ user switches

    def set_voice(self, on: bool) -> str | None:
        if on == self.voice_on:
            return None
        if not on:
            self._out(self.link.turn_off() if self.link else [])
            self.mic_on = False
            process, self.process = self.process, None
            if process is not None:
                process.shutdown()
            self.voice_on = False
            self.status = {}
            self.message = "Voice is off."
            self.changed.emit()
            return None
        if self.link is None:
            return "Voice needs a Doomscroll Together session with an approved friend."
        if not self.available:
            return "Voice needs the Microsoft Edge WebView2 Runtime, which is not installed."
        self.process = self._factory()
        for name, slot in (
            ("signal_out", self._signal_out),
            ("status", self._on_status),
            ("mic_result", self._on_mic),
            ("devices", self._on_devices),
            ("closed", self._on_closed),
        ):
            getattr(self.process, name).connect(slot)
        if not self.process.start():
            self.process = None
            return "The voice process could not start."
        self.process.volume(self.volume)
        if self.ptt:
            self.process.send({"cmd": "ptt", "on": True})
        self.voice_on = True
        self.message = f"Waiting for {self.peer} to turn voice on."
        self._out(self.link.turn_on())
        self._maybe_join()
        self.changed.emit()
        return None

    def set_mic(self, on: bool) -> str | None:
        """Only from the user's microphone switch (after its confirmation)."""
        if not on:
            if self.process is not None:
                self.process.mic(False)
            self.mic_on = False
            self.changed.emit()
            return None
        if not self.voice_on or self.process is None:
            return "Turn voice on first."
        self.process.mic(True, self.mic_device)
        self.mic_on = True
        self.changed.emit()
        return None

    def set_mute(self, on: bool) -> None:
        self.muted = on
        if self.process is not None:
            self.process.mute(on)
        self.changed.emit()

    def set_friend_mute(self, on: bool) -> None:
        self.friend_muted = on
        if self.process is not None:
            self.process.friend_mute(on)
        self.changed.emit()

    def set_volume(self, value: float) -> None:
        self.volume = max(0.0, min(1.0, value))
        if self.process is not None:
            self.process.volume(self.volume)

    def set_microphone(self, device: str) -> None:
        self.mic_device = device
        if self.mic_on and self.process is not None:
            self.process.mic(False)
            self.process.mic(True, device)

    def set_speaker(self, device: str) -> None:
        if self.process is not None:
            self.process.speaker(device)

    @property
    def connection_lost(self) -> bool:
        return self.voice_on and (self.status or {}).get("connection") in ("failed", "disconnected")

    def reconnect(self) -> str | None:
        """After a lost connection: leave and rejoin the call (both people stay on). The
        microphone is not turned back on by itself; consent is asked again with its switch."""
        if not self.voice_on or self.link is None:
            return "Voice is off."
        self.set_voice(False)
        return self.set_voice(True)

    def push_to_talk(self, on: bool) -> None:
        self.ptt = on
        if self.process is not None:
            self.process.send({"cmd": "ptt", "on": on})
        self.changed.emit()

    def talk(self, down: bool) -> None:
        if self.process is not None and self.ptt:
            self.process.send({"cmd": "talk", "down": down})

    def shutdown(self) -> None:
        if self.link is not None and self.voice_on:
            self._out(self.link.turn_off())
        self.detach("the app closed")

    # ------------------------------------------------------------------ internals

    def _out(self, messages: list[dict]) -> None:
        send = self._send
        if send is None:
            return
        for msg in messages:
            if not send(msg):
                log.warning("Voice message not sent (session not ready)")

    def _maybe_join(self) -> None:
        if self.link is None or self.process is None:
            return
        role = self.link.should_join()
        if role:
            self._connection = None
            self.process.join(role)
            self.message = f"Connecting voice with {self.peer}..."

    def _signal_out(self, msg: dict) -> None:
        if self.link is not None:
            try:
                self._out(self.link.outgoing(msg))
            except VoiceLinkError as exc:
                log.warning("Voice signalling message dropped: %s", exc)

    def _on_incoming(self, msg: dict) -> None:
        link = self.link
        if link is None:
            return
        try:
            result = link.incoming(msg)
        except VoiceLinkError as exc:
            log.warning("Voice message from the friend refused: %s", exc)
            return
        if result is None:
            return
        if result["kind"] == "ready":
            if self.voice_on:
                self._maybe_join()
            else:
                self.message = f"{self.peer} turned voice on. Turn it on to talk."
            self.changed.emit()
        elif result["kind"] == "off":
            # The friend left the call: our side leaves too and the microphone stops.
            if self.process is not None:
                self.process.mic(False)
                self.process.leave()
            self.mic_on = False
            self._connection = "left"
            self.message = f"{self.peer} turned voice off."
            self.changed.emit()
        elif result["kind"] == "signal" and self.process is not None and self.voice_on:
            self.process.signal_in(result["msg"])

    def _on_status(self, status: dict) -> None:
        self.status = status
        connection = status.get("connection")
        if self._connection == "left" and connection == "connected":
            return  # a report from before the friend left; the call is ending
        if connection != self._connection:  # messages follow changes, not every report
            self._connection = connection
            if connection == "connected":
                self.message = f"Voice connected with {self.peer}."
            elif connection in ("failed", "disconnected"):
                self.message = (
                    "The voice connection was lost. Use Reconnect, or turn voice off and on."
                )
        if self.mic_on and not status.get("micActive") and status.get("micError"):
            self.mic_on = False
            if status.get("micError") == "device removed":
                self.message = (
                    "The microphone was disconnected. Choose another one and turn it on again."
                )
        self.changed.emit()

    def _on_mic(self, result: dict) -> None:
        if not result.get("ok") and not result.get("off"):
            self.mic_on = False
            self.message = f"The microphone could not start ({result.get('error', 'unknown')})."
            self.changed.emit()

    def _on_devices(self, devices: list) -> None:
        self.devices = [d for d in devices if isinstance(d, dict)]
        self.changed.emit()

    def _on_closed(self, reason: str) -> None:
        if self.voice_on:
            self.voice_on = False
            self.mic_on = False
            self.process = None
            self.message = f"Voice stopped: {reason}."
            self.changed.emit()
