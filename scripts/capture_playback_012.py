"""Brief 012 evidence 16: open-palm Play / Pause state transitions with the real extension.

Microsoft Edge with the unpacked extension (0.6.0) opens the local YouTube Shorts *fixture*
page (no YouTube content, no network); the app's real controller sends the commands a palm
produces. Captured after each step: the page (with the video's paused flag overlaid by the
fixture) and the controller's verified outcome. Steps: playing -> palm (pause) -> palm
(resume) -> a stale duplicate command (no change) -> manual pause -> palm (resume).

Usage: python scripts/capture_playback_012.py --out screenshots/brief012
"""

from __future__ import annotations

import argparse
import base64
import io
import socket
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.image as mpimg  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from tests.browser_helpers import Browser, find_browser, serve_youtube_fixture  # noqa: E402
from tests.helpers import wait_until  # noqa: E402

from interactive_scrolling.actions.types import ActionType  # noqa: E402
from interactive_scrolling.integrations.youtube.bridge import BridgeServer  # noqa: E402
from interactive_scrolling.integrations.youtube.controller import (  # noqa: E402
    YouTubeShortsController,
)

FIXTURE = (ROOT / "tests" / "fixtures" / "youtube_shorts.html").read_bytes()
TOKEN = "capture-pairing-token-0123456789abcd"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    executable = find_browser(prefer_extension_support=True)
    if executable is None:
        print("Microsoft Edge not found")
        return 1
    port = free_port()
    bridge = BridgeServer(port, TOKEN)
    assert bridge.start()
    controller = YouTubeShortsController(bridge)
    browser = Browser(executable, free_port(), extension=True)
    panels = []
    try:
        worker = browser.extension_worker()
        worker.eval(
            f"chrome.storage.local.set({{token: '{TOKEN}', port: {port}}}).then(() => connect())"
        )
        assert wait_until(lambda: len(bridge.clients()) == 1, timeout_s=10)
        page = browser.new_tab()
        serve_youtube_fixture(page, {"/shorts/": (FIXTURE, "text/html")})
        page.call("Page.navigate", url="https://www.youtube.com/shorts/aaaaaaaaaa1?signed_in=1")
        page.wait_for("document.readyState === 'complete' && !!document.querySelector('video')")
        assert wait_until(lambda: controller.status().ready, timeout_s=10)
        page.wait_for("!document.querySelector('#shorts-player video').paused")

        def paused() -> bool:
            return bool(page.eval("document.querySelector('#shorts-player video').paused"))

        def capture(title: str, outcome: str) -> None:
            shot = page.call("Page.captureScreenshot", format="png")
            image = mpimg.imread(io.BytesIO(base64.b64decode(shot["data"])), format="png")
            state = "paused" if paused() else "playing"
            panels.append((title, outcome, state, image))

        capture("Start", "video playing")
        r = controller.execute(ActionType.TOGGLE_PLAYBACK, uuid.uuid4().hex, 3.0)
        capture("Open palm", f"{r.status.value}: {r.detail}")
        time.sleep(1.2)
        r = controller.execute(ActionType.TOGGLE_PLAYBACK, uuid.uuid4().hex, 3.0)
        capture("Open palm again", f"{r.status.value}: {r.detail}")
        (client,) = bridge.clients()
        stale = bridge.request(
            client.client_id,
            uuid.uuid4().hex,
            "toggle_playback",
            "aaaaaaaaaa1",
            2.0,
            expect_paused=True,
        )
        capture("Delayed duplicate\n(decided on 'paused')", f"{stale.outcome}: {stale.reason}")
        page.eval("document.querySelector('#shorts-player video').pause()")
        wait_until(lambda: controller.status().paused is True, timeout_s=3)
        capture("Paused with the mouse", "manual change")
        r = controller.execute(ActionType.TOGGLE_PLAYBACK, uuid.uuid4().hex, 3.0)
        capture("Open palm", f"{r.status.value}: {r.detail}")
    finally:
        browser.close()
        bridge.stop()
    fig, axes = plt.subplots(1, len(panels), figsize=(3.2 * len(panels), 5.2))
    for ax, (title, outcome, state, image) in zip(axes, panels, strict=True):
        ax.imshow(image)
        ax.axis("off")
        ax.set_title(f"{title}\n-> {outcome}\nvideo: {state}", fontsize=9)
    fig.suptitle(
        "Open-palm Play / Pause with the real extension 0.6.0 on the local Shorts fixture page "
        "(no YouTube content)",
        fontsize=10,
    )
    fig.tight_layout()
    path = args.out / "16_open_palm_play_pause_transitions.png"
    fig.savefig(path, dpi=100)
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
