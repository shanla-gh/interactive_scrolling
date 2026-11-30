"""The official YouTube embedded player for the Shared Feed (Brief 013, M97).

The Guest's app plays the Short the Host shares *from YouTube*, in the official IFrame
player (Qt WebEngine). Rules from YouTube's Required Minimum Functionality that this widget
keeps (docs/architecture/SHARED_FEED.md):

* nothing is drawn over the player (gaze and effects are shown beside it, never on it);
* the player is at least 200 x 200 pixels and keeps YouTube's controls;
* the client identifies itself through the HTTP Referer: the player page is served from
  ``http://127.0.0.1:<port>`` and passes that ``origin`` to the player;
* playback starts muted and only while the player is visible (one player in the window).

Qt WebEngine is optional (about +150 MB in the package). Without it the widget says so and the
Guest keeps watching through screen sharing (``available`` is False).
"""

from __future__ import annotations

import logging
import socket
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtWidgets import QLabel, QStackedLayout, QWidget

from interactive_scrolling.integrations.coop.feed import VIDEO_ID

log = logging.getLogger(__name__)

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<style>html,body{margin:0;background:#000;height:100%;overflow:hidden}#p{width:100%;height:100%}
</style></head><body><div id="p"></div><script>
window.state = {ready: false, state: -1, error: null, time: -1, video: null, rate: 1};
var tag = document.createElement('script');
tag.src = 'https://www.youtube.com/iframe_api';
document.head.appendChild(tag);
var player = null;
function onYouTubeIframeAPIReady() {
  player = new YT.Player('p', {
    playerVars: {enablejsapi: 1, origin: location.origin, playsinline: 1, controls: 1,
                 mute: 1, rel: 0},
    events: {
      onReady: function () { window.state.ready = true; },
      onStateChange: function (e) { window.state.state = e.data; },
      onError: function (e) { window.state.error = e.data; }
    }
  });
}
function cmd(name, a) {
  if (!player || !window.state.ready) return false;
  if (name === 'load') { window.state.error = null; window.state.video = a;
                         player.loadVideoById(a); }
  else if (name === 'play') player.playVideo();
  else if (name === 'pause') player.pauseVideo();
  else if (name === 'seek') player.seekTo(a, true);
  else if (name === 'rate') player.setPlaybackRate(a);
  return true;
}
setInterval(function () {
  if (player && window.state.ready && player.getCurrentTime) {
    window.state.time = player.getCurrentTime();
    if (player.getPlaybackRate) window.state.rate = player.getPlaybackRate();
  }
}, 250);
</script></body></html>"""

ERRORS = {
    2: "the video id was rejected",
    5: "the player could not play this video",
    100: "the video is unavailable (removed or private)",
    101: "the owner does not allow playing it in other apps",
    150: "the owner does not allow playing it in other apps",
    153: "YouTube did not accept this app's identification",
}
SYNC_TOLERANCE_S = 1.5
"""Seek only when the Guest is further than this from the Host's position."""


def webengine_available() -> bool:
    try:
        import PySide6.QtWebEngineWidgets  # noqa: F401
    except ImportError:
        return False
    return True


class _PageServer:
    def __init__(self) -> None:
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path not in ("/", "/player"):
                    self.send_error(404)
                    return
                body = PAGE.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args) -> None:  # type: ignore[no-untyped-def]
                pass

        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self) -> None:
        self.server.shutdown()


class EmbeddedPlayer(QWidget):
    """Plays one video id in the official player and follows play / pause / position."""

    changed = Signal(str)
    """A user-readable state ("loading", "playing", "paused", an error)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(225, 400)  # 9:16, well above the 200 x 200 minimum
        self._stack = QStackedLayout(self)
        self.message = QLabel("")
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.setWordWrap(True)
        self._stack.addWidget(self.message)
        self.view = None
        self._server: _PageServer | None = None
        self.available = webengine_available()
        self.video: str | None = None
        self.state = "idle"
        self.error: str | None = None
        self.position = -1.0
        self.seeks = 0
        self._pending: tuple[str, bool, float | None] | None = None
        self._poll = QTimer(self)
        self._poll.setInterval(250)
        self._poll.timeout.connect(self._read_state)
        if not self.available:
            self.message.setText(
                "The official YouTube player is not part of this build; watch the Host's "
                "Short in your screen-sharing app."
            )

    def _ensure_view(self) -> bool:
        if not self.available:
            return False
        if self.view is None:
            from PySide6.QtWebEngineWidgets import QWebEngineView

            self._server = _PageServer()
            self.view = QWebEngineView(self)
            self._stack.addWidget(self.view)
            self.view.load(QUrl(f"http://127.0.0.1:{self._server.port}/player"))
            self._poll.start()
        self._stack.setCurrentWidget(self.view)
        return True

    def _js(self, code: str, callback: Callable | None = None) -> None:
        if self.view is not None:
            if callback is None:
                self.view.page().runJavaScript(code)
            else:
                self.view.page().runJavaScript(code, 0, callback)

    def follow(
        self, video: str | None, paused: bool, position: float | None, rate: float = 1.0
    ) -> None:
        """Bring the player to the Host's state (called on every feed message)."""
        if video is None or not VIDEO_ID.match(video):
            self.stop("Your friend is not sharing a Short right now.")
            return
        if not self._ensure_view():
            return
        if video != self.video:
            self.video = video
            self.state = "loading"
            self.error = None
            self.changed.emit("loading")
        self._pending = (video, paused, position, rate)
        self._apply()

    def _apply(self) -> None:
        pending = self._pending
        if pending is None:
            return
        video, paused, position, rate = pending
        # Brief 015: the Host's speed (YouTube may refuse it; the player reports what it plays).
        self._js(f"window.state.rate === {float(rate)} ? true : cmd('rate', {float(rate)})")
        # ``video`` matched VIDEO_ID (letters, digits, - and _), so it is safe inside quotes.
        self._js(f"window.state.video === '{video}' ? true : cmd('load', '{video}')")
        self._js(f"cmd('{'pause' if paused else 'play'}')")
        if (
            position is not None
            and position >= 0
            and self.position >= 0
            and abs(self.position - position) > SYNC_TOLERANCE_S
        ):
            self.seeks += 1
            self._js(f"cmd('seek', {float(position)})")

    def _read_state(self) -> None:
        self._js("JSON.stringify(window.state)", self._on_state)

    def _on_state(self, text) -> None:  # type: ignore[no-untyped-def]
        import json

        try:
            st = json.loads(text) if isinstance(text, str) else None
        except ValueError:
            st = None
        if not isinstance(st, dict) or self.video is None:
            return  # stopped: the page's "cued" state is not a new video loading
        self.position = float(st.get("time", -1) or -1)
        error = st.get("error")
        if isinstance(error, int):
            self.error = ERRORS.get(error, f"player error {error}")
            self.state = "unavailable"
            self.changed.emit(self.error)
            return
        names = {1: "playing", 2: "paused", 3: "buffering", 0: "ended", 5: "loading"}
        state = names.get(st.get("state"), self.state)
        if state != self.state:
            self.state = state
            self.changed.emit(state)
        if st.get("ready") and self._pending and self.state in ("loading",):
            self._apply()

    def stop(self, message: str) -> None:
        self._pending = None
        self.video = None
        self.state = "idle"
        self._js("player && player.stopVideo && player.stopVideo()")
        self.message.setText(message)
        self._stack.setCurrentWidget(self.message)

    def shutdown(self) -> None:
        self._poll.stop()
        if self.view is not None:
            self.view.setUrl(QUrl("about:blank"))
        if self._server is not None:
            self._server.stop()
            self._server = None
