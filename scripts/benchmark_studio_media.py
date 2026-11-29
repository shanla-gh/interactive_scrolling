"""Doomscroll Studio webcam media between two processes on this computer (Brief 012, CP 85.5).

The Host (this process) and the Guest (a child process) run a real Co-op session over
loopback, approve, and both share *synthetic* 640 x 360 camera pictures at the media rate
limit for ``--seconds``. Measured per direction: delivered frames per second, frame age at
the receiver (sender clock to receive clock - the same clock here, so it is the transport and
decode delay), encode and decode time, bandwidth, and both processes' CPU. Then the Host
switches sharing off and the time until the Guest's picture is cleared is measured.

One computer, loopback: not a two-computer or VPN measurement. Brief 013: the connection uses
TLS 1.3 when available; the negotiated cipher is reported for both sides.

Usage: python scripts/benchmark_studio_media.py [--seconds 20] [--json reports/b12/media.json]
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[1]


def synthetic(i: int) -> np.ndarray:
    image = np.zeros((360, 640, 3), dtype=np.uint8)
    image[..., 0] = np.linspace(0, 255, 640, dtype=np.uint8)[None, :]
    image[..., 1] = (i * 7) % 255
    image[150:210, (i * 9) % 600 : (i * 9) % 600 + 40, 2] = 255
    return image


def pump(media, seconds: float) -> None:  # type: ignore[no-untyped-def]
    end = time.monotonic() + seconds
    i = 0
    while time.monotonic() < end:
        if media.peer is not None:
            media.peer.offer(synthetic(i))
        i += 1
        time.sleep(1 / 30)  # the camera's rate; the media rate limit decides what is sent


def summary(peer) -> dict:  # type: ignore[no-untyped-def]
    s = peer.stats

    def med(values) -> float | None:  # type: ignore[no-untyped-def]
        return round(statistics.median(values), 2) if values else None

    def p95(values) -> float | None:  # type: ignore[no-untyped-def]
        v = sorted(values)
        return round(v[int(0.95 * (len(v) - 1))], 2) if v else None

    return {
        "sent": s.sent,
        "dropped_unsent": s.dropped_unsent,
        "received": s.received,
        "rejected": s.rejected,
        "receive_fps": round(s.receive_fps(), 2),
        "encode_ms_median": med(s.encode_ms),
        "decode_ms_median": med(s.decode_ms),
        "frame_age_ms_median": med(s.age_ms),
        "frame_age_ms_p95": p95(s.age_ms),
        "bytes_sent": s.bytes_sent,
    }


def child(port: int, code: str, seconds: float) -> int:
    from interactive_scrolling.integrations.coop.session import CoopGuest
    from interactive_scrolling.integrations.studio.media import ShareMode
    from interactive_scrolling.integrations.studio.session import StudioMedia

    guest = CoopGuest("Guest")
    guest.connect("127.0.0.1", port, code)
    deadline = time.monotonic() + 10
    while not guest.approved and time.monotonic() < deadline:
        time.sleep(0.05)
    media = StudioMedia()
    media.set_mode(ShareMode.CAMERA)
    while time.monotonic() < deadline and not media.reconcile(None, guest).connected:
        time.sleep(0.1)
    proc = psutil.Process()
    proc.cpu_percent(None)
    pump(media, seconds)
    cpu = proc.cpu_percent(None) / psutil.cpu_count()
    # Wait for the host's "sharing off" and report when the picture was cleared.
    cleared = None
    end = time.monotonic() + 5
    while time.monotonic() < end:
        if media.peer is not None and media.peer.remote_view()[0] == "not shared":
            cleared = time.time()
            break
        time.sleep(0.005)
    client = media._client
    out = {
        "guest": summary(media.peer),
        "guest_cpu_percent": round(cpu, 2),
        "guest_cipher": client.cipher if client is not None else None,
        "cleared_at": cleared,
    }
    print("RESULT " + json.dumps(out), flush=True)
    media.stop("done")
    guest.disconnect()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seconds", type=float, default=20.0)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--child", nargs=2, metavar=("PORT", "CODE"))
    args = parser.parse_args()
    if args.child:
        return child(int(args.child[0]), args.child[1], args.seconds)

    from interactive_scrolling.actions.dispatcher import ActionDispatcher
    from interactive_scrolling.integrations.coop.session import CoopHost
    from interactive_scrolling.integrations.studio.media import ShareMode
    from interactive_scrolling.integrations.studio.session import StudioMedia

    dispatcher = ActionDispatcher(None)
    host = CoopHost(dispatcher, "Host", port=0, bind="127.0.0.1")
    code = host.start()
    proc = subprocess.Popen(
        [sys.executable, __file__, "--seconds", str(args.seconds), "--child", str(host.port), code],
        stdout=subprocess.PIPE,
        text=True,
        cwd=ROOT,
    )
    deadline = time.monotonic() + 10
    while not host.status().pending_approval and time.monotonic() < deadline:
        time.sleep(0.05)
    host.approve()
    media = StudioMedia()
    media.set_mode(ShareMode.CAMERA)
    while time.monotonic() < deadline and not media.reconcile(host, None).connected:
        time.sleep(0.1)
    me = psutil.Process()
    me.cpu_percent(None)
    pump(media, args.seconds)
    host_cpu = me.cpu_percent(None) / psutil.cpu_count()
    host_side = summary(media.peer)
    off_at = time.time()
    media.set_mode(ShareMode.OFF)
    output, _ = proc.communicate(timeout=30)
    line = next((x for x in output.splitlines() if x.startswith("RESULT ")), None)
    result = json.loads(line[7:]) if line else {"error": "no result from the guest process"}
    cleared = result.pop("cleared_at", None)
    report = {
        "seconds": args.seconds,
        "frames": "synthetic 640 x 360, shared at 320 px width",
        "host": host_side,
        "host_cpu_percent": round(host_cpu, 2),
        "host_cipher": media._server.cipher if media._server is not None else None,
        **result,
        "sharing_off_to_cleared_ms": round((cleared - off_at) * 1000, 1) if cleared else None,
        "kbit_s_host_to_guest": round(host_side["bytes_sent"] * 8 / 1000 / args.seconds, 1),
    }
    media.stop("done")
    host.stop()
    dispatcher.shutdown()
    print(json.dumps(report, indent=1))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
