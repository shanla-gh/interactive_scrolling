"""Frame-level trace of the motion engine on a recorded segment (Brief 013, CP 91.2).

For every frame of the selected segments: time, pose label, fingertip position (image
fraction), the recognizers' candidates, rejections and confirmed events. Used to explain why
an intended stroke was missed and why its return became a command.

Usage:
    python scripts/motion_trace_013.py recordings/gestures_X.json --label point_up_x4
        [--set name=value ...] [--events-only]
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import benchmark_motion as bm  # noqa: E402

from interactive_scrolling.config.settings import GestureSettings  # noqa: E402
from interactive_scrolling.gestures.engine import GestureEngine  # noqa: E402
from interactive_scrolling.gestures.recognizers import RecognizerOptions  # noqa: E402
from interactive_scrolling.motion.analyzer import MotionAnalyzer  # noqa: E402


def parse_set(items: list[str]) -> dict:
    out: dict = {}
    for item in items:
        name, value = item.split("=", 1)
        current = getattr(GestureSettings(), name)
        if isinstance(current, bool):
            out[name] = value.lower() in ("1", "true", "yes")
        elif isinstance(current, float):
            out[name] = float(value)
        elif isinstance(current, int):
            out[name] = int(value)
        else:
            out[name] = type(current)(value) if not isinstance(current, str) else value
    return out


def trace(path: Path, labels: set[str], settings: GestureSettings, events_only: bool) -> list:
    frames = json.loads(path.read_text(encoding="utf-8"))["frames"]
    analyzer = MotionAnalyzer()
    engine = GestureEngine(settings, RecognizerOptions())
    rows = []
    t0 = None
    for frame in frames:
        tracking = bm.tracking_of(frame, False)
        out = engine.update(tracking, analyzer.update(tracking))
        if frame["label"] not in labels:
            continue
        t0 = t0 if t0 is not None else frame["t_ns"]
        t = (frame["t_ns"] - t0) / 1e9
        hand = tracking.hands[0] if tracking.hands else None
        tip = (
            (round(float(hand.landmarks[8][0]), 3), round(float(hand.landmarks[8][1]), 3))
            if hand is not None
            else None
        )
        cands = [f"{c.gesture.value}:{c.progress:.2f}" for c in out.candidates]
        rej = out.rejection
        ev = [e.gesture.value for e in out.events]
        line = {
            "seg": frame["segment"],
            "t": round(t, 3),
            "pose": out.pose,
            "tip": tip,
            "cand": cands,
            "rej": f"{rej.gesture.value} {rej.code} {rej.reason} {rej.measured}/{rej.required}"
            if rej
            else "",
            "event": ev,
        }
        if not events_only or ev or rej:
            rows.append(line)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("recording", type=Path)
    parser.add_argument("--label", action="append", required=True)
    parser.add_argument("--set", action="append", default=[])
    parser.add_argument("--events-only", action="store_true")
    args = parser.parse_args()
    settings = replace(GestureSettings(), **parse_set(args.set))
    for r in trace(args.recording, set(args.label), settings, args.events_only):
        print(
            f"seg {r['seg']:2d} t {r['t']:6.3f} {str(r['pose']):10s} tip {r['tip']} "
            f"{' '.join(r['cand'])} {r['rej']} {'EVENT ' + ','.join(r['event']) if r['event'] else ''}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
