"""Brief 013, CP 92.1-92.3: which hand feature carries a swipe best (development recordings).

For each candidate reference point, per recording:

* rest jitter - the median frame-to-frame movement (palm lengths) in the ``neg_rest`` segments
  (hand visible and still, or not doing anything);
* stroke amplitude - in the labelled swipe segments, the largest net movement along the
  expected axis within any 0.35 s window, per segment (median over segments);
* the ratio (amplitude / jitter): how far a stroke stands out from noise.

Candidates: index fingertip (8), index DIP (7), index PIP (6), index MCP (5), wrist (0), palm
centre (mean of 0, 5, 9, 13, 17), fingertip relative to the MCP (finger flexion component) and
the fingertip-minus-palm movement. One person, development data, 30 fps camera.

Usage: python scripts/motion_features_013.py [--json reports/b13/features.json]
"""

from __future__ import annotations

import argparse
import itertools
import json
import statistics
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
AXIS = {"up": (1, -1), "down": (1, 1), "left": (0, -1), "right": (0, 1)}


def label_direction(label: str) -> str | None:
    for word in ("up", "down", "left", "right"):
        if f"_{word}" in label and not label.startswith(("neg_", "calib_")):
            return word
    return None


def features(lm: np.ndarray) -> dict[str, np.ndarray]:
    palm = lm[[0, 5, 9, 13, 17], :2].mean(axis=0)
    return {
        "fingertip (8)": lm[8, :2],
        "index DIP (7)": lm[7, :2],
        "index PIP (6)": lm[6, :2],
        "index MCP (5)": lm[5, :2],
        "wrist (0)": lm[0, :2],
        "palm centre": palm,
        "fingertip - MCP": lm[8, :2] - lm[5, :2],
        "fingertip - palm": lm[8, :2] - palm,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    out: dict = {}
    for path in sorted((ROOT / "recordings").glob("gestures_*.json")):
        frames = json.loads(path.read_text(encoding="utf-8"))["frames"]
        jitter: dict[str, list[float]] = {}
        segs: dict[tuple, list] = {}
        for f in frames:
            hands = f.get("hands") or []
            if not hands:
                continue
            h = hands[0]
            lm = np.array(h["lm"], dtype=float)
            w, hgt = f.get("w", 1280), f.get("h", 720)
            lm = lm[:, :2] * np.array([w, hgt])
            scale = np.linalg.norm(lm[0] - lm[9])  # wrist to middle MCP: one palm length
            if scale < 1:
                continue
            segs.setdefault((f["segment"], f["label"]), []).append(
                (f["t_ns"] / 1e9, features(lm), scale)
            )
        for (_, label), rows in segs.items():
            if label == "neg_rest":
                for (_, a, s), (_, b, _) in itertools.pairwise(rows):
                    for name in a:
                        jitter.setdefault(name, []).append(
                            float(np.linalg.norm(b[name] - a[name]) / s)
                        )
        amp: dict[str, list[float]] = {}
        for (_, label), rows in segs.items():
            direction = label_direction(label)
            if direction is None:
                continue
            axis, sign = AXIS[direction]
            for name in rows[0][1]:
                best = 0.0
                for i, (t0, f0, s0) in enumerate(rows):
                    for t1, f1, _ in rows[i + 1 :]:
                        if t1 - t0 > 0.35:
                            break
                        best = max(best, sign * (f1[name][axis] - f0[name][axis]) / s0)
                amp.setdefault(name, []).append(best)
        out[path.stem] = {
            name: {
                "rest_jitter_palms": round(statistics.median(jitter[name]), 4)
                if jitter.get(name)
                else None,
                "stroke_amplitude_palms": round(statistics.median(amp[name]), 3)
                if amp.get(name)
                else None,
            }
            for name in (amp or jitter)
        }
        for v in out[path.stem].values():
            j, a = v["rest_jitter_palms"], v["stroke_amplitude_palms"]
            v["ratio"] = round(a / j, 1) if j and a else None
    for rec, table in out.items():
        print("==", rec)
        for name, v in table.items():
            print(
                f"   {name:18s} jitter {v['rest_jitter_palms']}  "
                f"amplitude {v['stroke_amplitude_palms']}  ratio {v['ratio']}"
            )
    if args.json:
        args.json.write_text(json.dumps(out, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
