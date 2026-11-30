"""Brief 015 (M119): verify that the player's Referer mechanism sends the configured identity.

Runs only against a LOCAL echo server (never YouTube) with a deliberately fake test identity:
a WebView2 window (pywebview, the same path as the Shared Feed player process) loads a page
from the echo server, which records the Referer it receives - once with the identity hook, once
without. Proves the header mechanism; it says nothing about YouTube accepting any identity.

Usage: python scripts/verify_player_identity_015.py [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TEST_IDENTITY = "identity-mechanism-test.invalid"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    import webview

    from interactive_scrolling.ui.player_host import needs_identity

    seen: list[str | None] = []

    class Echo(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            seen.append(self.headers.get("Referer"))
            body = b"<html><body>echo</body></html>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a) -> None:  # type: ignore[no-untyped-def]
            pass

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = ThreadingHTTPServer(("127.0.0.1", port), Echo)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    results = {}
    for hooked in (True, False):
        seen.clear()
        win = webview.create_window("identity check", f"http://127.0.0.1:{port}/page")
        if hooked:

            def on_request(request, win=win) -> None:  # type: ignore[no-untyped-def]
                if needs_identity(request.url, ("127.0.0.1",)):
                    request.headers["Referer"] = f"https://{TEST_IDENTITY}/"

            win.events.request_sent += on_request

        def done(win=win) -> None:  # type: ignore[no-untyped-def]
            import time

            time.sleep(2.0)
            win.destroy()

        webview.start(done, gui="edgechromium")
        results["with_hook" if hooked else "without_hook"] = list(seen)
    server.shutdown()
    results["expected"] = f"https://{TEST_IDENTITY}/"
    results["ok"] = results["with_hook"][:1] == [results["expected"]] and results["without_hook"][
        :1
    ] != [results["expected"]]
    print(json.dumps(results, indent=1))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0 if results["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
