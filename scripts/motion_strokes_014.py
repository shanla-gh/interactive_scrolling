# ruff: noqa: E501 - research tool: long result-print lines
"""Brief 014: what separates a deliberate stroke from its return in real motion?

For every labelled vertical / horizontal segment of the development recordings, the tracked
point (index fingertip, or the palm centre) is split into monotonic movements along the
segment's axis. Each movement gets its direction, amplitude (palms), peak speed (palms/s),
duration and pose share. Movements in the prompted direction are "strokes"; the opposite ones
are "returns" (or wind-ups). Their distributions show which features can tell them apart.

Development data only (Brief 013 sessions, right and left). Never run on the held-out file.
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from motion_eval_014 import SETS, segments  # noqa: E402

AXIS = {"up": (1, -1), "down": (1, 1), "left": (0, None), "right": (0, None)}
LABEL_DIR = {
    "b13_up_return_x5": "up",
    "b13_flick_up_x5": "up",
    "b13_slow_up_x3": "up",
    "b13_rhythm_up_x6": "up",
    "b13_hand_up_x4": "up",
    "b13_down_return_x5": "down",
    "b13_flick_down_x5": "down",
    "b13_rhythm_down_x4": "down",
    "b13_hand_down_x4": "down",
    "b13_left_x4": "left",
    "b13_right_x4": "right",
}
MIN_AMP = 0.25  # palms: smaller wiggles are not movements


def palm_scale(lm: np.ndarray, w: int, h: int) -> float:
    p = lm[:, :2] * (w, h)
    return float(np.linalg.norm(p[9] - p[0])) or 1.0


def movements(ts, pos, scale):  # type: ignore[no-untyped-def]
    """Monotonic movements of a 1-D signal (palms) after light smoothing."""
    if len(pos) < 5:
        return []
    x = np.convolve(pos, np.ones(3) / 3, mode="same")
    x[0], x[-1] = pos[0], pos[-1]
    out, start = [], 0
    sign = 0
    for i in range(1, len(x)):
        s = np.sign(x[i] - x[i - 1])
        if s == 0:
            continue
        if sign == 0:
            sign = s
        elif s != sign:
            out.append((start, i - 1, sign))
            start, sign = i - 1, s
    out.append((start, len(x) - 1, sign))
    res = []
    for a, b, sgn in out:
        amp = abs(x[b] - x[a]) / scale
        if amp < MIN_AMP or b <= a:
            continue
        dt = (ts[b] - ts[a]) / 1e9
        v = np.abs(np.diff(x[a : b + 1])) / scale / np.maximum(np.diff(ts[a : b + 1]) / 1e9, 1e-3)
        res.append(
            {"sign": int(sgn), "amp": amp, "dur": dt, "peak": float(v.max()), "a": a, "b": b}
        )
    return res


def main() -> int:
    rows = []
    for path in SETS["dev14"]:
        frames = json.loads(path.read_text(encoding="utf-8"))["frames"]
        w, h = frames[0]["w"], frames[0]["h"]
        for (_, label), a, b in segments(frames):
            d = LABEL_DIR.get(label)
            if d is None:
                continue
            axis = 1 if d in ("up", "down") else 0
            want = {"up": -1, "down": 1, "left": None, "right": None}[d]
            for point in ("tip", "palm"):
                ts, pos, scales = [], [], []
                for f in frames[a:b]:
                    if not f["hands"]:
                        continue
                    lm = np.asarray(f["hands"][0]["lm"], dtype=float)
                    p = lm[8] if point == "tip" else lm[[0, 5, 9, 13, 17]].mean(axis=0)
                    ts.append(f["t_ns"])
                    pos.append(p[axis] * (w if axis == 0 else h))
                    scales.append(palm_scale(lm, w, h))
                if len(ts) < 10:
                    continue
                scale = statistics.median(scales)
                ms = movements(np.asarray(ts), np.asarray(pos), scale)
                if want is None:
                    # horizontal: decide the stroke sign as the sign with the larger mean peak?
                    # No - use the label: image x grows to the right of the picture; the user's
                    # left is the picture's right for a non-mirrored camera. Report both signs.
                    for m in ms:
                        rows.append(
                            {
                                "rec": path.stem[-15:],
                                "label": label,
                                "point": point,
                                "dir": d,
                                "kind": f"sign{m['sign']:+d}",
                                **{k: m[k] for k in ("amp", "dur", "peak")},
                            }
                        )
                    continue
                for m in ms:
                    kind = "stroke" if m["sign"] == want else "return"
                    rows.append(
                        {
                            "rec": path.stem[-15:],
                            "label": label,
                            "point": point,
                            "dir": d,
                            "kind": kind,
                            **{k: m[k] for k in ("amp", "dur", "peak")},
                        }
                    )
    out = ROOT / "reports" / "b14" / "strokes_dev14.json"
    out.write_text(json.dumps(rows, indent=0), encoding="utf-8")

    def q(vals, p):  # type: ignore[no-untyped-def]
        v = sorted(vals)
        return round(v[int(p * (len(v) - 1))], 2) if v else None

    for point in ("tip", "palm"):
        for d in ("up", "down", "left", "right"):
            for kind in sorted({r["kind"] for r in rows if r["dir"] == d}):
                sel = [
                    r for r in rows if r["point"] == point and r["dir"] == d and r["kind"] == kind
                ]
                if not sel:
                    continue
                print(
                    f"{point:4s} {d:5s} {kind:7s} n {len(sel):3d} | amp p10/50/90 "
                    f"{q([r['amp'] for r in sel], 0.1)}/{q([r['amp'] for r in sel], 0.5)}/{q([r['amp'] for r in sel], 0.9)} "
                    f"| peak {q([r['peak'] for r in sel], 0.1)}/{q([r['peak'] for r in sel], 0.5)}/{q([r['peak'] for r in sel], 0.9)} "
                    f"| dur {q([r['dur'] for r in sel], 0.1)}/{q([r['dur'] for r in sel], 0.5)}/{q([r['dur'] for r in sel], 0.9)}"
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
