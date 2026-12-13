"""Offline movement labels for prompted directional segments (Brief 016A, M158).

Segment-level scoring (``scripts/benchmark_motion.py``) counts events per prompt; it cannot say
whether a Down in an "up x6" segment was the *return* of a missed Up. This module segments the
control fingertip's trajectory inside a prompted directional segment into monotonic movements
along the prompt's axis and labels them:

* a movement in the prompted direction: ``stroke`` (an intended command);
* the opposite movement: ``return``;
* movements below ``MIN_AMP_PALMS``: ignored (wiggles).

These are **weak labels** (Brief 014 method): the prompt says what the person was asked to do,
not what they did on each movement - extra repetitions, wind-ups and hand repositioning are
labelled by direction alone. They are offline (the whole segment is seen), which is fine for
labelling and never used by a candidate. Annotated recordings (``research.annotations``)
replace them in Brief 016B.
"""

from __future__ import annotations

import itertools
import math

import numpy as np

from interactive_scrolling.research.trajectories import Move, TruthMove

NS = 1_000_000_000
MIN_AMP_PALMS = 0.5
SMOOTH = 3
DIRECTION_AXIS = {"up": (1, -1), "down": (1, 1), "left": (0, -1), "right": (0, 1)}
"""User frame: axis 0 = x towards the user's right (image x flipped), axis 1 = y down."""


def _tip(hand: dict, w: int, h: int) -> tuple[float, float]:
    lm = hand["lm"]
    return (-lm[8][0] * w, lm[8][1] * h)


def control_track(frames: list[dict]) -> list[tuple[int, float, float, float]]:
    """``(t_ns, x, y, palm_px)`` of the control fingertip in user-frame pixels: one hand per
    frame (the one nearest the previous fingertip)."""
    out: list[tuple[int, float, float, float]] = []
    last: tuple[float, float] | None = None
    for f in frames:
        hands = f.get("hands") or []
        if not hands:
            continue
        w, h = f["w"], f["h"]
        hand = hands[0]
        if len(hands) > 1 and last is not None:
            hand = min(hands, key=lambda hd, w=w, h=h: math.dist(_tip(hd, w, h), last))
        lm = hand["lm"]
        palm = math.hypot((lm[9][0] - lm[0][0]) * w, (lm[9][1] - lm[0][1]) * h)
        x, y = _tip(hand, w, h)
        last = (x, y)
        out.append((f["t_ns"], x, y, max(palm, 1.0)))
    return out


def label_segment(frames: list[dict], direction: str, start_index: int = 0) -> list[TruthMove]:
    """Weakly labelled movements of one prompted segment (see module docstring)."""
    track = control_track(frames)
    if len(track) < 5:
        return []
    axis, sign = DIRECTION_AXIS[direction]
    scale = float(np.median([p[3] for p in track]))
    ts = np.array([p[0] for p in track], dtype=np.int64)
    pos = np.array([p[1 + axis] for p in track]) / scale
    x = np.convolve(pos, np.ones(SMOOTH) / SMOOTH, mode="same")
    x[0], x[-1] = pos[0], pos[-1]
    turns = turning_points(x, MIN_AMP_PALMS / 2)
    out: list[TruthMove] = []
    for a, b in itertools.pairwise(turns):
        amp = x[b] - x[a]
        if abs(amp) < MIN_AMP_PALMS or b <= a:
            continue
        # Trim the dwell at both ends: the movement is where the position is between 10 % and
        # 90 % of the way, extended to the last / first sample still at the start / end level.
        lo, hi = x[a] + 0.1 * amp, x[a] + 0.9 * amp
        inside = [i for i in range(a, b + 1) if (x[i] - lo) * (hi - x[i]) >= 0]
        if inside:
            a, b = max(a, inside[0] - 1), min(b, inside[-1] + 1)
        moved = 1 if amp > 0 else -1
        user_dir = next(d for d, (ax, sg) in DIRECTION_AXIS.items() if ax == axis and sg == moved)
        kind = "stroke" if moved == sign else "return"
        dur = (ts[b] - ts[a]) / NS
        move = Move(kind, user_dir, round(float(abs(amp)), 3), round(float(dur), 3))
        out.append(TruthMove(start_index + len(out), move, int(ts[a]), int(ts[b])))
    return out


def turning_points(x: np.ndarray, band: float) -> list[int]:
    """Indices of alternating extremes of ``x`` (a zig-zag filter with hysteresis ``band``)."""
    turns = [0]
    ext, trend = 0, 0
    for i in range(1, len(x)):
        if trend == 0:
            if abs(x[i] - x[0]) >= band:
                trend, ext = (1 if x[i] > x[0] else -1), i
            continue
        if (x[i] - x[ext]) * trend > 0:
            ext = i
        elif (x[ext] - x[i]) * trend >= band:
            turns.append(ext)
            trend, ext = -trend, i
    if ext != turns[-1]:
        turns.append(ext)
    return turns
