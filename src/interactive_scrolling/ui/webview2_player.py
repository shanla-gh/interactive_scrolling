"""Shared Feed player backed by Microsoft Edge WebView2 in a child process (Brief 014).

Same interface as ``EmbeddedPlayer`` (Qt WebEngine), so the Shared Feed window can use
either. WebView2 needs no large runtime in the package (the Evergreen WebView2 Runtime is part
of Windows 11 and installed on most Windows 10 computers) and only about 2 MB of Python
packages (pywebview, pythonnet); see docs/architecture/WEBVIEW2_VS_WEBENGINE.md.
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

from interactive_scrolling.integrations.coop.feed import VIDEO_ID

log = logging.getLogger(__name__)

ERRORS = {
    2: "the video id was rejected",
    5: "the player could not play this video",
    100: "the video is unavailable (removed or private)",
    101: "the owner does not allow playing it in other apps",
    150: "the owner does not allow playing it in other apps",
    153: "YouTube did not accept this app's identification",
}
NAMES = {1: "playing", 2: "paused", 3: "buffering", 0: "ended", 5: "loading", -1: "loading"}


def runtime_version() -> str | None:
    """The installed Evergreen WebView2 Runtime version (registry), or ``None``."""
    if sys.platform != "win32":
        return None
    import winreg

    key = r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for root, path in (
        (winreg.HKEY_LOCAL_MACHINE, key.replace("SOFTWARE\\", "SOFTWARE\\WOW6432Node\\")),
        (winreg.HKEY_LOCAL_MACHINE, key),
        (winreg.HKEY_CURRENT_USER, key),
    ):
        with contextlib.suppress(OSError), winreg.OpenKey(root, path) as k:
            version, _ = winreg.QueryValueEx(k, "pv")
            if version and version != "0.0.0.0":
                return str(version)
    return None


def available() -> bool:
    try:
        import webview  # noqa: F401
    except ImportError:
        return False
    return runtime_version() is not None


def child_command(port: int, token: str) -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--shared-feed-player", str(port), token]
    return [sys.executable, "-m", "interactive_scrolling", "--shared-feed-player", str(port), token]


class WebView2Player(QObject):
    changed = Signal(str)
    _report = Signal(dict)

    def __init__(self, parent: QObject | None = None, layout: str = "tall") -> None:
        super().__init__(parent)
        self.layout = layout
        """"tall" (Shared Feed, 9:16) or "wide" (Watch Studio, 16:9)."""
        self.available = available()
        self.video: str | None = None
        self.state = "idle"
        self.error: str | None = None
        self.position = -1.0
        self.rate = 1.0
        """Brief 015: the speed the player reports (YouTube does not guarantee a requested one)."""
        self._proc: subprocess.Popen | None = None
        self._conn: socket.socket | None = None
        self._listener: socket.socket | None = None
        self._send_lock = threading.Lock()
        self._latest: dict | None = None
        """The newest follow / stop command, sent as soon as the player has connected."""
        self._report.connect(self._on_report)
        self.message = (
            ""
            if self.available
            else "The Microsoft Edge WebView2 Runtime is not installed, so the YouTube player "
            "cannot open here; watch the Host's Short in your screen-sharing app."
        )

    # ------------------------------------------------------------------ process

    def _ensure(self) -> bool:
        if not self.available:
            return False
        if self._proc is not None and self._proc.poll() is None:
            return True  # running (it may still be connecting: commands wait in _latest)
        self._start()
        return self._proc is not None

    def _start(self) -> None:
        token = secrets.token_hex(16)
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(20)
        self._listener = listener
        port = listener.getsockname()[1]
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        import os

        from interactive_scrolling.ui.player_host import LAYOUT_ENV

        env = dict(os.environ)
        if self.layout == "wide":
            env[LAYOUT_ENV] = "wide"
        else:
            env.pop(LAYOUT_ENV, None)
        self._proc = subprocess.Popen(child_command(port, token), creationflags=flags, env=env)
        # The player window takes a few seconds to start: never wait on the UI thread.
        threading.Thread(target=self._accept, args=(listener, token), daemon=True).start()

    def _accept(self, listener: socket.socket, token: str) -> None:
        try:
            conn, _ = listener.accept()
            stream = conn.makefile("r", encoding="utf-8")
            hello = json.loads(stream.readline() or "{}")
        except (OSError, ValueError) as exc:
            log.warning("Shared Feed player did not start: %s", exc)
            self._report.emit({"closed": True, "failed": True})
            return
        if not secrets.compare_digest(str(hello.get("token", "")), token):
            conn.close()
            self._report.emit({"closed": True, "failed": True})
            return
        conn.settimeout(None)
        self._conn = conn
        if self._latest is not None:
            self._send(self._latest)
        with contextlib.suppress(OSError, ValueError):
            for raw in stream:
                data = json.loads(raw)
                if isinstance(data, dict):
                    self._report.emit(data)
        self._report.emit({"closed": True})

    def _send(self, msg: dict) -> None:
        conn = self._conn
        if conn is None:
            return
        with self._send_lock, contextlib.suppress(OSError):
            conn.sendall((json.dumps(msg) + "\n").encode())

    # ------------------------------------------------------------------ interface

    def follow(
        self, video: str | None, paused: bool, position: float | None, rate: float = 1.0
    ) -> None:
        if video is None or not VIDEO_ID.match(video):
            self.stop("Your friend is not sharing a Short right now.")
            return
        if not self._ensure():
            return
        if video != self.video:
            self.video = video
            self.state = "loading"
            self.error = None
            self.changed.emit("loading")
        self._latest = {
            "cmd": "follow",
            "video": video,
            "paused": paused,
            "position": position,
            "rate": rate,
        }
        self._send(self._latest)

    def stop(self, message: str) -> None:
        self.video = None
        self.state = "idle"
        self.message = message
        self._latest = {"cmd": "stop"}
        self._send(self._latest)

    def shutdown(self) -> None:
        self._send({"cmd": "quit"})
        conn, self._conn = self._conn, None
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
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()

    def _on_report(self, data: dict) -> None:
        if data.get("closed"):
            self._conn = None
            if data.get("failed"):
                self.error = "the player could not start"
                self.changed.emit(self.error)
                return
            if self.video is not None:
                self.state = "closed"
                self.changed.emit("the player window was closed")
            return
        if self.video is None:
            return
        t = data.get("time")
        self.position = float(t) if isinstance(t, int | float) else -1.0
        rate = data.get("rate")
        if isinstance(rate, int | float) and not isinstance(rate, bool):
            self.rate = float(rate)
        error = data.get("error")
        if isinstance(error, int):
            self.error = ERRORS.get(error, f"player error {error}")
            if self.state != "unavailable":
                self.state = "unavailable"
                self.changed.emit(self.error)
            return
        state = NAMES.get(data.get("state"), self.state)
        if not data.get("visible", True) and state == "paused":
            state = "paused (window minimized)"
        if state != self.state:
            self.state = state
            self.changed.emit(state)
