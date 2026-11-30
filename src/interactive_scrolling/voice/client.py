"""The app side of the voice process (Brief 015, M121), like ``ui.webview2_player``.

``VoiceProcess`` starts ``--voice-host PORT TOKEN`` on demand, sends commands and turns the
process's reports into Qt signals on the UI thread. It never decides consent: ``mic(True)``
is called only from the user's explicit microphone switch.
"""

from __future__ import annotations

import contextlib
import json
import logging
import secrets
import socket
import subprocess
import sys
import threading

from PySide6.QtCore import QObject, Signal

log = logging.getLogger(__name__)


def child_command(port: int, token: str) -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--voice-host", str(port), token]
    return [sys.executable, "-m", "interactive_scrolling", "--voice-host", str(port), token]


class VoiceProcess(QObject):
    signal_out = Signal(dict)
    """A WebRTC signalling message from the page, to relay to the friend."""
    status = Signal(dict)
    mic_result = Signal(dict)
    devices = Signal(list)
    ready = Signal()
    closed = Signal(str)
    _report = Signal(dict)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        from interactive_scrolling.ui.webview2_player import available

        self.available = available()
        self._proc: subprocess.Popen | None = None
        self._conn: socket.socket | None = None
        self._listener: socket.socket | None = None
        self._lock = threading.Lock()
        self._queue: list[dict] = []
        self.last_status: dict = {}
        self._report.connect(self._on_report)

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def start(self) -> bool:
        if not self.available:
            return False
        if self.running:
            return True
        token = secrets.token_hex(16)
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(30)
        self._listener = listener
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        self._proc = subprocess.Popen(
            child_command(listener.getsockname()[1], token), creationflags=flags
        )
        threading.Thread(target=self._accept, args=(listener, token), daemon=True).start()
        return True

    def _accept(self, listener: socket.socket, token: str) -> None:
        try:
            conn, _ = listener.accept()
            stream = conn.makefile("r", encoding="utf-8")
            hello = json.loads(stream.readline() or "{}")
        except (OSError, ValueError) as exc:
            log.warning("Voice process did not start: %s", exc)
            self._report.emit({"closed": "the voice process did not start"})
            return
        if not secrets.compare_digest(str(hello.get("token", "")), token):
            conn.close()
            self._report.emit({"closed": "the voice process could not be verified"})
            return
        conn.settimeout(None)
        with self._lock:
            self._conn = conn
            queued, self._queue = self._queue, []
        for msg in queued:
            self.send(msg)
        with contextlib.suppress(OSError, ValueError):
            for raw in stream:
                data = json.loads(raw)
                if isinstance(data, dict):
                    self._report.emit(data)
        self._report.emit({"closed": "voice ended"})

    def send(self, msg: dict) -> None:
        with self._lock:
            conn = self._conn
            if conn is None:
                self._queue.append(msg)
                return
        with contextlib.suppress(OSError):
            conn.sendall((json.dumps(msg) + "\n").encode())

    # ------------------------------------------------------------------ commands

    def join(self, role: str) -> None:
        self.send({"cmd": "join", "role": role})

    def signal_in(self, msg: dict) -> None:
        self.send({"cmd": "signal", "msg": msg})

    def mic(self, on: bool, device: str = "") -> None:
        self.send({"cmd": "mic", "on": on, "device": device})

    def mute(self, on: bool) -> None:
        self.send({"cmd": "mute", "on": on})

    def friend_mute(self, on: bool) -> None:
        self.send({"cmd": "friend_mute", "on": on})

    def volume(self, value: float) -> None:
        self.send({"cmd": "volume", "value": max(0.0, min(1.0, value))})

    def speaker(self, device: str) -> None:
        self.send({"cmd": "speaker", "device": device})

    def leave(self) -> None:
        self.send({"cmd": "leave"})

    def shutdown(self) -> None:
        """Ends the call and the process; the microphone is released with it."""
        self.send({"cmd": "quit"})
        with self._lock:
            conn, self._conn = self._conn, None
            self._queue.clear()
        if conn is not None:
            with contextlib.suppress(OSError):
                conn.close()
        if self._listener is not None:
            with contextlib.suppress(OSError):
                self._listener.close()
            self._listener = None
        proc, self._proc = self._proc, None
        if proc is not None:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    def _on_report(self, data: dict) -> None:
        if "closed" in data:
            with self._lock:
                self._conn = None
            self.last_status = {}
            self.closed.emit(str(data["closed"]))
        elif "signal" in data and isinstance(data["signal"], dict):
            self.signal_out.emit(data["signal"])
        elif "status" in data and isinstance(data["status"], dict):
            self.last_status = data["status"]
            self.status.emit(data["status"])
        elif "mic" in data and isinstance(data["mic"], dict):
            self.mic_result.emit(data["mic"])
        elif "devices" in data and isinstance(data["devices"], list):
            self.devices.emit(data["devices"])
        elif data.get("ready"):
            self.ready.emit()
