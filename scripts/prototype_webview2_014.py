"""Brief 014 (CP 110.2): the official YouTube player in Microsoft Edge WebView2 (pywebview).

Same page, same measurements as ``prototype_embedded_player_013.py`` (Qt WebEngine), so the
two engines can be compared directly: the player page is served from
``http://127.0.0.1:<port>`` (HTTP Referer identifies the client, ``origin`` set), one visible
405 x 720 window, nothing drawn over the player, muted start. Per video: time to "ready" and to
the first "playing", player error code, pause / resume latency through the documented API,
``seekTo`` accuracy, and the memory and CPU of this process plus its WebView2 child processes.

Runs in a separate environment with ``pywebview`` (not a project dependency yet):
    python -m venv wv2env && wv2env\\Scripts\\python -m pip install pywebview==6.2.1 psutil
    wv2env\\Scripts\\python scripts\\prototype_webview2_014.py --ids ID1 ID2 --json out.json
"""

from __future__ import annotations

import argparse
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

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
        def do_GET(self) -> None:  # noqa: N802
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
    import psutil
    import webview

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--ids", nargs="+", required=True)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    server, port = serve()
    t_start = time.perf_counter()
    window = webview.create_window("WebView2 player", "about:blank", width=405, height=720)
    results: list[dict] = []
    proc = psutil.Process()

    def js(code: str):  # type: ignore[no-untyped-def]
        try:
            return window.evaluate_js(code)
        except Exception:  # noqa: BLE001 - page not ready
            return None

    def wait(code: str, timeout: float) -> float | None:
        t0 = time.perf_counter()
        while time.perf_counter() - t0 < timeout:
            if js(code):
                return time.perf_counter() - t0
            time.sleep(0.02)
        return None

    def run() -> None:
        results.append({"engine_start_s": round(time.perf_counter() - t_start, 3)})
        for video in args.ids:
            t0 = time.perf_counter()
            window.load_url(f"http://127.0.0.1:{port}/v/{video}")
            mine = f"window.state && window.state.video === '{video}'"
            ready = wait(f"{mine} && window.state.ready !== null", 25)
            playing = wait(f"{mine} && window.state.events.some(e => e[1] === 1)", 25)
            error = js(f"{mine} ? window.state.error : 'page not loaded'")
            if error in ("", None):
                error = None
            row: dict = {
                "video": video,
                "ready_s": round(ready, 3) if ready is not None else None,
                "first_playing_s": round(time.perf_counter() - t0, 3)
                if playing is not None
                else None,
                "error": error,
            }
            if playing is not None and error is None:
                time.sleep(1.0)
                kids = proc.children(recursive=True)
                for p in [proc, *kids]:
                    p.cpu_percent(None)
                time.sleep(2.0)
                cpu = sum(p.cpu_percent(None) for p in [proc, *kids] if p.is_running())
                row["cpu_percent_of_machine"] = round(cpu / psutil.cpu_count(), 2)
                row["rss_mb_with_webview2"] = round(
                    sum(p.memory_info().rss for p in [proc, *kids] if p.is_running()) / 2**20
                )
                row["webview2_processes"] = len(kids)
                js("player.pauseVideo()")
                pause = wait("player.getPlayerState() === 2", 5)
                js("player.playVideo()")
                resume = wait("player.getPlayerState() === 1", 5)
                js("player.seekTo(2.0, true)")
                time.sleep(0.5)
                row["pause_s"] = round(pause, 3) if pause is not None else None
                row["resume_s"] = round(resume, 3) if resume is not None else None
                row["seek_to_2s_reads"] = js("player.getCurrentTime()")
            results.append(row)
            print(json.dumps(row), flush=True)
        window.destroy()

    webview.start(run, gui="edgechromium")
    server.shutdown()
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
