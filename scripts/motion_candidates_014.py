
"""Brief 014 alternative recognition architectures (offline candidates, development data).

``Z``: a pose-free movement-segmentation recognizer on the raw index-fingertip trajectory
(architectures B/C of the brief: relative trajectory + velocity state machine). The fingertip
of the first tracked hand is split into movements with a turning-point filter (hysteresis);
a swipe fires while a movement is under way, as soon as it has travelled ``distance`` palms
along a clearly dominant axis at a mean speed of at least ``speed`` palms/s. The movement right
after an emitted one, in the opposite direction, is its return (not emitted) unless it goes
``beyond`` distances past the emitted movement's start.

It is scored by ``motion_eval_014`` with the same rules as the engine. NOTE: its turning-point
segmentation is the same kind used for the *aligned* ground truth, so the aligned metric
flatters it; compare candidates on the prompt-based metric and the negatives.

Usage: python scripts/motion_candidates_014.py [--distance 0.8] [--speed 1.8]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from interactive_scrolling.gestures.types import GestureType as G  # noqa: E402
from motion_eval_014 import SETS, Event, evaluate, line  # noqa: E402
from motion_strokes_014 import palm_scale  # noqa: E402

NS = 1_000_000_000
GESTURE = {
    (1, -1): G.INDEX_SWIPE_UP,
    (1, 1): G.INDEX_SWIPE_DOWN,
    (0, 1): G.INDEX_SWIPE_LEFT,
    (0, -1): G.INDEX_SWIPE_RIGHT,
}


def candidate_z(
    distance: float = 0.8,
    speed: float = 1.8,
    turn: float = 0.3,
    beyond: float = 1.0,
    dominance: float = 1.5,
    return_s: float = 1.5,
):  # type: ignore[no-untyped-def]
    def run(frames: list[dict]) -> list[Event]:
        events: list[Event] = []
        start = None  # (t, x, y) of the current movement's start (palms)
        ext = None
        axis_sign = None
        emitted_here = False
        last_emit = None  # (gesture, start xy, t of emission, axis, sign)
        lost = 0
        for f in frames:
            if not f["hands"]:
                lost += 1
                if lost > 6:  # 0.2 s without the hand: start over
                    start = ext = axis_sign = None
                continue
            lost = 0
            lm = np.asarray(f["hands"][0]["lm"], dtype=float)
            sc = palm_scale(lm, f["w"], f["h"])
            p = np.array([lm[8][0] * f["w"], lm[8][1] * f["h"]]) / sc
            t = f["t_ns"]
            if start is None:
                start, ext, axis_sign, emitted_here = (t, p), (t, p), None, False
                continue
            d = p - start[1]
            if axis_sign is None:
                if np.max(np.abs(d)) >= turn:
                    ax = int(np.argmax(np.abs(d)))
                    axis_sign = (ax, int(np.sign(d[ax])))
                    ext = (t, p)
                continue
            ax, sg = axis_sign
            if (p[ax] - ext[1][ax]) * sg > 0:
                ext = (t, p)
            elif abs(p[ax] - ext[1][ax]) >= turn:
                # reversal: a new movement starts at the extreme
                start, ext, emitted_here = ext, (t, p), False
                axis_sign = (ax, -sg)
                continue
            if emitted_here:
                continue
            along = (p[ax] - start[1][ax]) * sg
            cross = abs(p[1 - ax] - start[1][1 - ax])
            elapsed = max((t - start[0]) / NS, 0.03)
            if along < distance or along < dominance * cross or along / elapsed < speed:
                continue
            g = GESTURE[(ax, sg)]
            if (
                last_emit is not None
                and (t - last_emit[2]) / NS <= return_s
                and last_emit[3] == ax
                and last_emit[4] == -sg
            ):
                past = (p[ax] - last_emit[1][ax]) * sg
                if past < beyond * distance:
                    emitted_here = True  # its return: followed, never emitted
                    continue
            events.append(Event(t, g, round(elapsed, 3), 0.0, "z"))
            last_emit = (g, start[1], t, ax, sg)
            emitted_here = True
        return events

    return run


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--distance", type=float, default=0.8)
    parser.add_argument("--speed", type=float, default=1.8)
    parser.add_argument("--set", default="dev14", choices=["dev14", "hist"])
    args = parser.parse_args()
    r, _ = evaluate(candidate_z(args.distance, args.speed), SETS[args.set])
    print(line(f"Z d{args.distance} v{args.speed} {args.set}", r))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
