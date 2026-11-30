"""The Shared Feed player process (Brief 014, CP 110.2): the official YouTube player in
Microsoft Edge WebView2.

Started by the app as a child process (``InteractiveScrolling.exe --shared-feed-player PORT
TOKEN`` or ``python -m interactive_scrolling --shared-feed-player PORT TOKEN``). WebView2 runs
its own window and message loop, which cannot share the Qt main thread, so the player lives in
its own process; a browser-engine failure never reaches the camera or gesture pipeline.

Control: a loopback TCP connection back to the app (``127.0.0.1:PORT``), authenticated by
the one-time ``TOKEN``; one JSON object per line.

* app -> player: ``{"cmd": "follow", "video": ID, "paused": bool, "position": seconds|null}``,
  ``{"cmd": "stop"}``, ``{"cmd": "quit"}``;
* player -> app (every 250 ms): ``{"state": int, "time": seconds, "error": int|null,
  "video": ID|null, "ready": bool, "visible": bool}``.

Player rules kept here (docs/architecture/SHARED_FEED.md): the page is the official IFrame
player with YouTube's controls, nothing is drawn over it, it starts muted, and it never plays
while the window is minimized (no background playback).
"""

from __future__ import annotations

import json
import os
import socket
import threading
import time

from interactive_scrolling.integrations.coop.feed import VIDEO_ID

IDENTITY_HOSTS = ("youtube.com", "youtube-nocookie.com")
"""Requests that carry the app identity (the embedded player and its API)."""


def identity_hosts() -> tuple[str, ...]:
    import os

    extra = os.environ.get("INTERACTIVE_SCROLLING_IDENTITY_TEST_HOST")  # verification only
    return (*IDENTITY_HOSTS, extra) if extra else IDENTITY_HOSTS


def needs_identity(url: str, hosts: tuple[str, ...]) -> bool:
    from urllib.parse import urlsplit

    host = (urlsplit(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in hosts)


SYNC_TOLERANCE_S = 0.6
"""Seek when further than this from the Host (Brief 014: 1.5 s left a steady 1.15 s offset,
because a new video starts at 0 while the Host is already further)."""
SEEK_HOLDOFF_S = 2.0
"""No second seek within this time (a seek needs buffering; never a seek loop)."""


LAYOUT_ENV = "INTERACTIVE_SCROLLING_PLAYER_LAYOUT"
"""Set by the app for the child process: ``wide`` (Watch Studio) or unset (Shared Feed)."""


def run(port: int, token: str) -> int:
    import webview

    from interactive_scrolling.ui.embedded_player import PAGE, _PageServer

    sock = socket.create_connection(("127.0.0.1", port), timeout=5)
    sock.settimeout(None)
    sock.sendall((json.dumps({"token": token}) + "\n").encode())
    reader = sock.makefile("r", encoding="utf-8")
    pages = _PageServer()
    # Brief 015.2: Watch Studio uses a 16:9 window for standard videos (RMF: at least 200 x 200
    # and large enough for the player's controls).
    wide = os.environ.get(LAYOUT_ENV) == "wide"
    window = webview.create_window(
        "Watch Studio - YouTube" if wide else "Shared Feed - YouTube",
        f"http://127.0.0.1:{pages.port}/player",
        width=960 if wide else 405,
        height=560 if wide else 760,
        min_size=(480, 300) if wide else (240, 420),
    )
    state = {"visible": True, "video": None, "pending": None, "quit": False, "seek_at": 0.0}
    lock = threading.Lock()
    _ = PAGE  # the page served by _PageServer (same as the Qt WebEngine player)

    def js(code: str):  # type: ignore[no-untyped-def]
        try:
            return window.evaluate_js(code)
        except Exception:
            return None

    def apply() -> None:
        with lock:
            pending = state["pending"]
            visible = state["visible"]
        if pending is None:
            return
        video, paused, position, rate = pending
        if state["video"] != video:
            if js(f"cmd('load', '{video}')"):
                state["video"] = video
            else:
                return
        js("cmd('pause')" if paused or not visible else "cmd('play')")
        # Brief 015: follow the Host's speed (the IFrame API does not guarantee it; the
        # report below carries what the player really plays).
        js(f"window.state.rate === {rate} ? true : cmd('rate', {rate})")
        now = js("window.state.time")
        playing = js("window.state.state") == 1
        if (
            position is not None
            and playing
            and isinstance(now, int | float)
            and now >= 0
            and abs(now - position) > SYNC_TOLERANCE_S
            and time.monotonic() - state["seek_at"] >= SEEK_HOLDOFF_S
        ):
            state["seek_at"] = time.monotonic()
            js(f"cmd('seek', {float(position) + 0.2})")  # + the seek's own buffering

    def on_minimized() -> None:
        with lock:
            state["visible"] = False
        js("cmd('pause')")  # never a background player

    def on_restored() -> None:
        with lock:
            state["visible"] = True
        apply()

    from interactive_scrolling.product import app_identity

    identity = app_identity()
    if identity:
        referer = f"https://{identity}/"
        hosts = identity_hosts()

        def on_request(request) -> None:  # type: ignore[no-untyped-def]
            # YouTube RMF, desktop apps: "set the Referer by adding it as an HTTP Header"
            # (CoreWebView2HttpRequestHeaders.SetHeader - pywebview applies changed headers).
            if needs_identity(request.url, hosts):
                request.headers["Referer"] = referer

        window.events.request_sent += on_request

    window.events.minimized += on_minimized
    window.events.restored += on_restored

    def commands() -> None:
        for raw in reader:
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            cmd = msg.get("cmd")
            if cmd == "quit":
                break
            if cmd == "stop":
                with lock:
                    state["pending"] = None
                    state["video"] = None
                js("player && player.stopVideo && player.stopVideo()")
            elif cmd == "follow":
                video = msg.get("video")
                if not isinstance(video, str) or not VIDEO_ID.match(video):
                    continue
                position = msg.get("position")
                if not isinstance(position, int | float) or isinstance(position, bool):
                    position = None
                rate = msg.get("rate", 1.0)
                if isinstance(rate, bool) or not isinstance(rate, int | float):
                    rate = 1.0
                rate = max(0.25, min(2.0, float(rate)))
                with lock:
                    state["pending"] = (video, msg.get("paused") is True, position, rate)
                apply()
        state["quit"] = True
        window.destroy()

    def reports() -> None:
        while not state["quit"]:
            st = js("JSON.stringify(window.state)")
            try:
                data = json.loads(st) if isinstance(st, str) else {}
            except ValueError:
                data = {}
            out = {
                "state": data.get("state", -1),
                "time": data.get("time", -1),
                "rate": data.get("rate", 1),
                "error": data.get("error"),
                "video": state["video"],
                "ready": bool(data.get("ready")),
                "visible": state["visible"],
            }
            if data.get("ready") and state["pending"] and state["video"] is None:
                apply()
            try:
                sock.sendall((json.dumps(out) + "\n").encode())
            except OSError:
                state["quit"] = True
                window.destroy()
                return
            time.sleep(0.25)

    def started() -> None:
        threading.Thread(target=commands, daemon=True).start()
        threading.Thread(target=reports, daemon=True).start()

    webview.start(started, gui="edgechromium")
    pages.stop()
    sock.close()
    return 0
