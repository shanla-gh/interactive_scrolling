"""Voice host pieces for a WebView2 process (Brief 015, M121).

* ``PageServer`` serves the voice page on 127.0.0.1 (a secure context for ``getUserMedia``).
* ``install_permission_gate`` makes the **application** decide WebView2 permission requests:
  the microphone is allowed only while ``consent()`` is true; the camera and every other
  permission are always denied; nothing is remembered in the browser profile. Without the
  gate WebView2 would show its own prompt, or reuse an earlier decision.
* ``Bridge`` is the page's ``pywebview.api``: signalling messages leave the page only through
  it, to a callback that relays them (over the encrypted session in the product; in-process
  in the probe).
"""

from __future__ import annotations

import contextlib
import json
import logging
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from interactive_scrolling.voice.page import PAGE

log = logging.getLogger(__name__)

MAX_SIGNAL_BYTES = 64 * 1024
SIGNAL_TYPES = ("offer", "answer", "ice", "bye")


class PageServer:
    def __init__(self) -> None:
        body = PAGE.encode("utf-8")

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                if self.path != "/voice":
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args) -> None:  # type: ignore[no-untyped-def]
                pass

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self._server.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/voice"
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()


def validate_signal(text: str) -> dict:
    """A signalling message from a page or from the network: size, JSON shape and type are
    checked before it is relayed or handed to a page."""
    if len(text.encode("utf-8")) > MAX_SIGNAL_BYTES:
        raise ValueError("signalling message too large")
    msg = json.loads(text)
    if not isinstance(msg, dict) or msg.get("type") not in SIGNAL_TYPES:
        raise ValueError("unknown signalling message")
    if msg["type"] in ("offer", "answer") and not isinstance(msg.get("sdp"), str):
        raise ValueError("offer / answer without an SDP")
    if msg["type"] == "ice" and not isinstance(msg.get("candidate"), dict):
        raise ValueError("ICE message without a candidate")
    return msg


class Bridge:
    """``js_api`` of the voice page."""

    def __init__(self, relay: Callable[[dict], None]) -> None:
        self._relay = relay

    def signal(self, text: str) -> bool:
        try:
            self._relay(validate_signal(text))
            return True
        except (ValueError, TypeError) as exc:
            log.warning("Voice signalling message refused: %s", exc)
            return False


_consent: list[Callable[[], bool]] = [lambda: False]
"""The process's one consent switch (a voice process serves one user)."""


def install_permission_gate(consent: Callable[[], bool]) -> None:
    """Hook WebView2's PermissionRequested for every window this process creates. Call before
    ``webview.start``. Records each decision in ``decisions`` (for tests and diagnostics)."""
    from webview.platforms import edgechromium

    _consent[0] = consent
    if getattr(edgechromium.EdgeChrome, "_voice_gate", False):
        return
    original = edgechromium.EdgeChrome.on_webview_ready

    def on_ready(self, sender, args) -> None:  # type: ignore[no-untyped-def]
        original(self, sender, args)
        if args.IsSuccess:
            sender.CoreWebView2.PermissionRequested += _decide

    edgechromium.EdgeChrome.on_webview_ready = on_ready
    edgechromium.EdgeChrome._voice_gate = True


decisions: list[tuple[str, bool]] = []


def _decide(sender, args) -> None:  # type: ignore[no-untyped-def]
    from Microsoft.Web.WebView2.Core import (  # type: ignore[import-not-found]
        CoreWebView2PermissionKind,
        CoreWebView2PermissionState,
    )

    kind = args.PermissionKind
    allow = kind == CoreWebView2PermissionKind.Microphone and bool(_consent[0]())
    args.State = CoreWebView2PermissionState.Allow if allow else CoreWebView2PermissionState.Deny
    with contextlib.suppress(Exception):  # older runtimes lack the property
        args.SavesInProfile = False  # decide again every time; never remembered
    decisions.append((str(kind), allow))
    log.info("WebView2 permission %s: %s", kind, "allowed" if allow else "denied")
