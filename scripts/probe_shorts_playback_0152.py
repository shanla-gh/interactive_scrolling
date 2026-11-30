# ruff: noqa: E501 - JavaScript and report lines
"""Brief 015.2 (M141): how a YouTube Short really ends, on the real site.

Opens youtube.com/shorts in a test Edge (signed out, fresh profile, sync off) and observes the
active video for ``--seconds``: its ``loop`` attribute, ``duration``, the media events
(``ended``, ``seeking``, ``seeked``, ``play``, ``pause``, ``ratechange``) and the position four
times a second, plus any change of the page URL (does YouTube advance by itself?). Nothing is
clicked except the cookie consent's "Reject all". Prints and optionally saves a JSON timeline.

    .venv\\Scripts\\python.exe scripts\\probe_shorts_playback_0152.py --seconds 70 --json reports\\b152\\shorts_playback.json
"""

from __future__ import annotations

import argparse
import itertools
import json
import socket
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.browser_helpers import Browser, find_browser  # noqa: E402

INSTALL = """(() => {
  if (window.__probe) return 'already';
  const log = [];
  window.__probe = log;
  const t0 = performance.now();
  let watched = null;
  function attach() {
    const v = [...document.querySelectorAll('video')].find(v => v.offsetParent !== null) || document.querySelector('video');
    if (!v || v === watched) return;
    watched = v;
    log.push({t: performance.now() - t0, kind: 'video', loop: v.loop, duration: v.duration, src: (v.currentSrc || '').slice(0, 30)});
    for (const name of ['ended', 'seeking', 'seeked', 'play', 'pause', 'ratechange', 'loadedmetadata', 'emptied']) {
      v.addEventListener(name, () => log.push({t: performance.now() - t0, kind: name, pos: v.currentTime, duration: v.duration, loop: v.loop, rate: v.playbackRate}));
    }
  }
  let lastPath = location.pathname, lastPos = null;
  setInterval(() => {
    attach();
    if (location.pathname !== lastPath) { log.push({t: performance.now() - t0, kind: 'url', from: lastPath, to: location.pathname}); lastPath = location.pathname; }
    if (watched) {
      const pos = watched.currentTime;
      log.push({t: performance.now() - t0, kind: 'pos', pos, duration: watched.duration, paused: watched.paused, loop: watched.loop});
      lastPos = pos;
    }
  }, 250);
  return 'installed';
})()"""


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--seconds", type=float, default=70.0)
    p.add_argument("--json", type=Path)
    args = p.parse_args()
    executable = find_browser(prefer_extension_support=True)
    browser = Browser(
        executable,
        free_port(),
        extension=False,
        headless=False,
        extra_args=("--disable-features=CalculateNativeWinOcclusion",),
    )
    try:
        page = browser.new_tab()
        page.call("Page.navigate", url="https://www.youtube.com/shorts")
        time.sleep(5)
        if "consent." in page.eval("location.host"):
            page.eval(
                "[...document.querySelectorAll('button')].find(b => b.innerText.trim() === 'Reject all').click()"
            )
            time.sleep(5)
        browser.activate(page)
        print("start:", page.eval("location.pathname"), page.eval(INSTALL))
        # Find a short Short (a viewer's ArrowDown key), so one observation covers a loop.
        duration = None
        for _ in range(20):
            time.sleep(2.5)
            duration = page.eval(
                "(() => { const v = [...document.querySelectorAll('video')].find(v => v.offsetParent !== null); return v ? v.duration : null; })()"
            )
            if isinstance(duration, int | float) and 5 < duration < 40:
                break
            for kind in ("keyDown", "keyUp"):
                page.call(
                    "Input.dispatchKeyEvent",
                    type=kind,
                    key="ArrowDown",
                    code="ArrowDown",
                    windowsVirtualKeyCode=40,
                )
        print("observing a Short of", duration, "s at", page.eval("location.pathname"))
        page.eval(
            "window.__probe && window.__probe.push({t: -1, kind: 'observe_start', path: location.pathname})"
        )
        if isinstance(duration, int | float) and duration < 40:
            args.seconds = max(args.seconds, 2.2 * duration + 5)
        end = time.monotonic() + args.seconds
        while time.monotonic() < end:
            time.sleep(1.0)
        log = page.eval("JSON.stringify(window.__probe || [])")
        events = json.loads(log)
    finally:
        browser.close()
    positions = [e for e in events if e["kind"] == "pos"]
    wraps = [(a, b) for a, b in itertools.pairwise(positions) if b["pos"] + 1.0 < a["pos"]]
    summary = {
        "videos": [e for e in events if e["kind"] == "video"],
        "media_events": [e for e in events if e["kind"] not in ("pos", "video")],
        "position_wraps": [
            {
                "t": round(b["t"] / 1000, 2),
                "from": round(a["pos"], 2),
                "to": round(b["pos"], 2),
                "duration": a["duration"],
            }
            for a, b in wraps
        ],
        "samples": len(positions),
        "first_last_positions": [positions[:3], positions[-3:]] if positions else [],
    }
    print(json.dumps({k: v for k, v in summary.items() if k != "media_events"}, indent=1))
    print(
        "media events:",
        [
            (round(e["t"] / 1000, 2), e["kind"], round(e.get("pos") or 0, 2))
            for e in summary["media_events"]
        ][:40],
    )
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
