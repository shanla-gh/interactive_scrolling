"""Brief 013, M97 prototype: the official YouTube embedded player inside the app (Qt WebEngine).

Purpose: find out whether a compliant integrated Shared Feed is technically possible - each
participant plays the video *from YouTube* in the official embedded player; only the video id
and playback commands would be exchanged (no media is retransmitted).

What it does: serves a small page from http://127.0.0.1:<port> (so the player gets an HTTP
Referer that identifies this client, as the Required Minimum Functionality demands), loads the
IFrame Player API with ``origin`` set, opens public Shorts by id one after another in a visible
window (one player, visible, nothing drawn over it), and measures:

* time from load to "ready" and to the first "playing" state, or the player's error code
  (101 / 150: embedding not allowed, 100: unavailable, 153: client not identified);
* pause and resume latency through ``pauseVideo`` / ``playVideo`` (scripted playback through the
  documented API);
* seek accuracy (``seekTo`` then ``getCurrentTime``);
* process memory and CPU while playing.

Not measured here: two players synchronized on two computers (one player per screen is the
rule for automatic playback), audio, advertisements.

Usage: python scripts/prototype_embedded_player_013.py --ids ID1 ID2 ... [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psutil

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<style>html,body{margin:0;background:#000;height:100%}#p{width:100%;height:100%}</style>
</head><body><div id="p"></div><script>
window.state = {video: '%VIDEO%', ready: null, events: [], error: null};
var tag = document.createElement('script');
tag.src = 'https://www.youtube.com/iframe_api';
document.head.appendChild(tag);
var player;
function onYouTubeIframeAPIReady() {
  player = new YT.Player('p', {
    videoId: '%VIDEO%',
    playerVars: {enablejsapi: 1, origin: location.origin, playsinline: 1, controls: 1,
                 mute: 1, autoplay: 1},
    events: {
      onReady: function () { window.state.ready = performance.now(); },
      onStateChange: function (e) { window.state.events.push([performance.now(), e.data]); },
      onError: function (e) { window.state.error = e.data; }
    }
  });
}
</script></body></html>"""


def serve() -> tuple[ThreadingHTTPServer, int]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            video = self.path.rsplit("/", 1)[-1][:32]
            if not video.replace("-", "").replace("_", "").isalnum():
                self.send_error(400)
                return
            body = PAGE.replace("%VIDEO%", video).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args) -> None:  # type: ignore[no-untyped-def]
            pass

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, port


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ids", nargs="+", required=True)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()

    from PySide6.QtCore import QEventLoop, QTimer, QUrl
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])
    server, port = serve()
    view = QWebEngineView()
    view.resize(405, 720)  # a 9:16 player, far above the 200 x 200 minimum
    view.show()
    proc = psutil.Process()

    def pump(seconds: float) -> None:
        loop = QEventLoop()
        QTimer.singleShot(int(seconds * 1000), loop.quit)
        loop.exec()

    def js(code: str):  # type: ignore[no-untyped-def]
        result: dict = {}
        loop = QEventLoop()

        def done(value) -> None:  # type: ignore[no-untyped-def]
            result["v"] = value
            loop.quit()

        view.page().runJavaScript(code, 0, done)
        QTimer.singleShot(3000, loop.quit)
        loop.exec()
        return result.get("v")

    def wait_state(code: str, timeout: float) -> float | None:
        start = time.perf_counter()
        while time.perf_counter() - start < timeout:
            if js(code):
                return time.perf_counter() - start
            pump(0.02)
        return None

    results = []
    for video in args.ids:
        t0 = time.perf_counter()
        view.load(QUrl(f"http://127.0.0.1:{port}/v/{video}"))
        mine = f"window.state && window.state.video === '{video}'"
        ready = wait_state(f"{mine} && window.state.ready !== null", 25)
        playing = wait_state(f"{mine} && window.state.events.some(e => e[1] === 1)", 25)
        error = js(f"{mine} ? window.state.error : 'page not loaded'")
        if not isinstance(error, int | float | str) or error in ("", None):
            error = None
        row: dict = {
            "video": video,
            "ready_s": round(ready + 0, 3) if ready is not None else None,
            "first_playing_s": round(time.perf_counter() - t0, 3) if playing is not None else None,
            "error": error,
        }
        if playing is not None and error is None:
            pump(1.0)
            proc.cpu_percent(None)
            pump(2.0)
            row["cpu_percent_of_machine"] = round(proc.cpu_percent(None) / psutil.cpu_count(), 2)
            row["rss_mb_self"] = round(proc.memory_info().rss / 2**20)
            row["rss_mb_with_webengine"] = round(
                (proc.memory_info().rss + sum(c.memory_info().rss for c in proc.children(True)))
                / 2**20
            )
            js("player.pauseVideo()")
            row["pause_s"] = wait_state("player.getPlayerState() === 2", 5)
            js("player.playVideo()")
            row["resume_s"] = wait_state("player.getPlayerState() === 1", 5)
            js("player.seekTo(2.0, true)")
            pump(0.5)
            row["seek_to_2s_reads"] = js("player.getCurrentTime()")
            for key in ("pause_s", "resume_s"):
                if row[key] is not None:
                    row[key] = round(row[key], 3)
        results.append(row)
        print(json.dumps(row), flush=True)
    server.shutdown()
    view.close()
    app.quit()
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
