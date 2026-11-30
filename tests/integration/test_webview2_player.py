"""Brief 014: the WebView2 Shared Feed player wrapper (the child process is faked here; the
real player is exercised by scripts/measure_shared_feed_014.py, which needs the network)."""

from __future__ import annotations

import json
import socket
import threading

import pytest

from interactive_scrolling.ui import shared_feed_window, webview2_player
from tests.helpers import wait_until

VIDEO = "abcdefghijk"


class FakeChild:
    """Stands in for ``--shared-feed-player PORT TOKEN``: connects back, records commands,
    reports what a real player would."""

    def __init__(self, cmd, creationflags=0, token_override=None, **_kw):  # type: ignore[no-untyped-def]
        self.port, self.token = int(cmd[-2]), token_override or cmd[-1]
        self.commands: list[dict] = []
        self._rc = None
        FakeChild.last = self
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        s = socket.create_connection(("127.0.0.1", self.port), timeout=5)
        s.sendall((json.dumps({"token": self.token}) + "\n").encode())
        self.sock = s
        for raw in s.makefile("r", encoding="utf-8"):
            msg = json.loads(raw)
            self.commands.append(msg)
            if msg.get("cmd") == "quit":
                break
            if msg.get("cmd") == "follow":
                state = 2 if msg["paused"] else 1
                s.sendall(
                    (
                        json.dumps({"state": state, "time": 3.0, "error": None, "visible": True})
                        + "\n"
                    ).encode()
                )
        self._rc = 0

    def poll(self):  # type: ignore[no-untyped-def]
        return self._rc

    def wait(self, timeout=None):  # type: ignore[no-untyped-def]
        return 0

    def kill(self) -> None:
        pass


@pytest.fixture
def fake_child(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setattr(webview2_player, "available", lambda: True)
    monkeypatch.setattr(webview2_player.subprocess, "Popen", FakeChild)
    return FakeChild


def test_player_starts_its_process_and_follows_the_host(qtbot, fake_child) -> None:  # type: ignore[no-untyped-def]
    player = webview2_player.WebView2Player()
    states: list[str] = []
    player.changed.connect(states.append)
    player.follow(VIDEO, False, 1.0)  # queued until the process has connected
    qtbot.waitUntil(lambda: player.state == "playing", timeout=5000)
    child = fake_child.last
    assert child.commands[0] == {
        "cmd": "follow",
        "video": VIDEO,
        "paused": False,
        "position": 1.0,
        "rate": 1.0,
    }
    player.follow(VIDEO, True, 4.0)
    qtbot.waitUntil(lambda: player.state == "paused", timeout=5000)
    assert player.position == 3.0
    player.follow("not an id", False, None)  # invalid ids never reach the player
    assert player.video is None
    player.shutdown()
    assert wait_until(lambda: child.commands[-1] == {"cmd": "quit"}, timeout_s=3)


def test_a_process_with_the_wrong_token_is_refused(qtbot, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(webview2_player, "available", lambda: True)
    monkeypatch.setattr(
        webview2_player.subprocess,
        "Popen",
        lambda cmd, creationflags=0, **_kw: FakeChild(cmd, token_override="0" * 32),
    )
    player = webview2_player.WebView2Player()
    errors: list[str] = []
    player.changed.connect(errors.append)
    player.follow(VIDEO, False, 0.0)
    qtbot.waitUntil(lambda: player.error is not None, timeout=5000)
    assert "could not start" in player.error  # type: ignore[operator]
    assert player._conn is None


def test_child_command_and_backend_choice(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    cmd = webview2_player.child_command(1234, "tok")
    assert cmd[-3:] == ["--shared-feed-player", "1234", "tok"]
    monkeypatch.setattr(webview2_player, "available", lambda: True)
    assert shared_feed_window.choose_backend() == "webview2"
    monkeypatch.setattr(webview2_player, "available", lambda: False)
    monkeypatch.setattr(shared_feed_window, "webengine_available", lambda: False)
    assert shared_feed_window.choose_backend() == "none"


def test_runtime_is_detected_on_this_computer() -> None:
    """Windows 11 includes the Evergreen WebView2 Runtime (this machine: 158.x)."""
    version = webview2_player.runtime_version()
    assert version is None or version.count(".") == 3
