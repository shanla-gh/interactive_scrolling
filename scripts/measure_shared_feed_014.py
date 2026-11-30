"""Brief 014 (CP 110.4): Shared Feed synchronization on one computer.

Real parts: a Co-op session over loopback (TLS 1.3, signed ``feed`` messages), the Guest's
WebView2 player process playing public Shorts from YouTube, and the Guest's Shared Feed
follow logic. **Simulated part:** the Host's playback timeline is a script (the Host's own
browser cannot play on the same screen at the same time - one autoplaying player per screen),
so the Host's position is the scripted clock, not a second real player.

Timeline: video A plays from 0 s, the Host pauses at 10 s, resumes at 14 s, seeks to 2 s at
18 s, switches to video B at 22 s, ends at 32 s. The Host sends its state on every change and
every 0.5 s (as the app's status refresh does). Measured: the Guest player's position minus the
Host's (absolute, while both play), the time from a Host change until the Guest player shows
it, the session traffic, and the number of seeks the Guest made.

Usage: python scripts/measure_shared_feed_014.py --a ID --b ID [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.integration.test_coop import Browser  # noqa: E402

from interactive_scrolling.actions.dispatcher import ActionDispatcher  # noqa: E402
from interactive_scrolling.integrations.coop.session import CoopGuest, CoopHost  # noqa: E402
from interactive_scrolling.ui.webview2_player import WebView2Player  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--a", required=True)
    parser.add_argument("--b", required=True)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    host = CoopHost(ActionDispatcher(Browser()), "Host", port=0, bind="127.0.0.1")
    code = host.start("Host", 0, "127.0.0.1")
    guest = CoopGuest("Guest")
    guest.connect("127.0.0.1", host.port, code)
    while not host.status().pending_approval:
        app.processEvents()
        time.sleep(0.02)
    host.approve(True)
    while not guest.approved:
        app.processEvents()
        time.sleep(0.02)
    player = WebView2Player()
    events: list[tuple[float, str]] = []
    player.changed.connect(lambda s: events.append((time.monotonic(), s)))
    sent_bytes = [0]
    real_send = host._send

    def counting_send(payload):  # type: ignore[no-untyped-def]
        sent_bytes[0] += len(json.dumps(payload)) + 64  # + signature and framing (approx.)
        real_send(payload)

    host._send = counting_send
    script = [  # (seconds, video, paused, position at that moment, rate)
        (0.0, args.a, False, 0.0, 1.0),
        (10.0, args.a, True, None, 1.0),
        (14.0, args.a, False, None, 1.0),
        (18.0, args.a, False, 2.0, 1.0),
        (22.0, args.b, False, 0.0, 1.0),
        (28.0, args.b, False, None, 1.5),  # Brief 015.2: the Host switches to 1.5x
    ]
    t0 = time.monotonic()
    host_state = {"video": args.a, "paused": False, "base": 0.0, "since": t0, "rate": 1.0}
    marks: list[tuple[str, float]] = []
    samples: list[dict] = []
    step = [0]

    def host_position(now: float) -> float:
        s = host_state
        return s["base"] if s["paused"] else s["base"] + (now - s["since"]) * s["rate"]

    def tick() -> None:
        now = time.monotonic()
        el = now - t0
        while step[0] < len(script) and el >= script[step[0]][0]:
            _, video, paused, pos, rate = script[step[0]]
            base = host_position(now) if pos is None else pos
            host_state.update(video=video, paused=paused, base=base, since=now, rate=rate)
            marks.append((f"{step[0]}:{video}:{'pause' if paused else 'play'}", now))
            host.send_feed(video, paused, base, force=True, rate=rate)
            step[0] += 1
        host.send_feed(
            host_state["video"], host_state["paused"], host_position(now), rate=host_state["rate"]
        )
        feed = guest.feed
        if feed is not None:
            player.follow(feed.video, feed.paused, feed.expected_position(time.time()), feed.rate)
        samples.append(
            {
                "t": round(el, 2),
                "host_video": host_state["video"],
                "host_paused": host_state["paused"],
                "host_pos": round(host_position(now), 2),
                "guest_video": player.video,
                "guest_state": player.state,
                "guest_pos": round(player.position, 2),
                "host_rate": host_state["rate"],
                "guest_rate": player.rate,
            }
        )
        if el > 40:
            app.quit()

    timer = QTimer()
    timer.timeout.connect(tick)
    timer.start(500)
    app.exec()
    player.shutdown()
    guest.disconnect()
    host.stop()

    def first_after(t_mark: float, pred) -> float | None:  # type: ignore[no-untyped-def]
        for t, s in events:
            if t >= t_mark and pred(s):
                return round(t - t_mark, 2)
        return None

    m = dict((k.split(":")[0], v) for k, v in marks)
    playing_err = [
        abs(s["guest_pos"] - s["host_pos"])
        for s in samples
        if s["guest_state"] == "playing"
        and not s["host_paused"]
        and s["guest_video"] == s["host_video"]
        and s["guest_pos"] >= 0
    ]

    def err(rate: float) -> dict | None:
        values = sorted(
            abs(x["guest_pos"] - x["host_pos"])
            for x in samples
            if x["guest_state"] == "playing"
            and not x["host_paused"]
            and x["guest_video"] == x["host_video"]
            and x["guest_pos"] >= 0
            and x["host_rate"] == rate
            and x["t"] > (30.0 if rate != 1.0 else 0.0)  # 2 s to settle after the change
        )
        if not values:
            return None
        return {
            "n": len(values),
            "median_ms": round(statistics.median(values) * 1000),
            "p90_ms": round(values[int(0.9 * (len(values) - 1))] * 1000),
        }

    result = {
        "position_error_1x": err(1.0),
        "position_error_1_5x": err(1.5),
        "guest_rates_reported_at_1_5x": sorted(
            {x["guest_rate"] for x in samples if x["host_rate"] == 1.5 and x["t"] > 30.0}
        ),
        "host": "simulated timeline (scripted clock)",
        "guest": "real WebView2 player, loopback TLS session",
        "first_playing_s": first_after(m["0"], lambda s: s == "playing"),
        "pause_propagation_s": first_after(m["1"], lambda s: s.startswith("paused")),
        "resume_propagation_s": first_after(m["2"], lambda s: s == "playing"),
        "video_change_to_playing_s": first_after(m["4"], lambda s: s == "playing"),
        "position_error_s": {
            "n": len(playing_err),
            "median": round(statistics.median(playing_err), 2) if playing_err else None,
            "p95": round(sorted(playing_err)[int(0.95 * (len(playing_err) - 1))], 2)
            if playing_err
            else None,
            "max": round(max(playing_err), 2) if playing_err else None,
        },
        "session_bytes_host_to_guest": sent_bytes[0],
        "bytes_per_second": round(sent_bytes[0] / 32, 1),
        "guest_events": [(round(t - t0, 2), s) for t, s in events],
    }
    print(json.dumps(result, indent=1))
    if args.json:
        args.json.write_text(json.dumps({**result, "samples": samples}, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
