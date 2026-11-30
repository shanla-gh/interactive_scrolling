
"""Brief 014 (CP 106.5): can a small learned model tell a deliberate stroke from a return?

Each vertical / horizontal movement of the index fingertip in the labelled segments of the
two Brief 013 development sessions is a sample: "stroke" (in the prompted direction) or
"return" (opposite). Features are **causal** - available when the movement is under way:
its amplitude, duration, mean and peak speed, the previous movement's same features, the gap
and dwell between them, where it starts and ends relative to the median hand position of the
last 3 s, and the pose share. Logistic regression (numpy, L2) with **session-level
separation**: train on the right-hand session, test on the left-hand session, and vice
versa. The mean speed alone is the reference rule.

Development data only. The held-out recording is never read.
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
from motion_strokes_014 import LABEL_DIR, movements, palm_scale  # noqa: E402

WANT = {"up": (1, -1), "down": (1, 1), "left": (0, 1), "right": (0, -1)}
"""axis and image sign of a stroke (user's left = image +x: the camera is not mirrored)."""
FEATURES = [
    "amp",
    "dur",
    "mean",
    "peak",
    "p_amp",
    "p_dur",
    "p_mean",
    "p_peak",
    "gap",
    "rel_start",
    "rel_end",
    "speed_ratio",
    "amp_ratio",
]


def samples(path: Path) -> list[dict]:
    frames = json.loads(path.read_text(encoding="utf-8"))["frames"]
    w, h = frames[0]["w"], frames[0]["h"]
    out = []
    for (_, label), a, b in segments(frames):
        d = LABEL_DIR.get(label)
        if d is None:
            continue
        axis, want = WANT[d]
        ts, pos, sc = [], [], []
        for f in frames[a:b]:
            if not f["hands"]:
                continue
            lm = np.asarray(f["hands"][0]["lm"], dtype=float)
            ts.append(f["t_ns"])
            pos.append(lm[8][axis] * (w if axis == 0 else h))
            sc.append(palm_scale(lm, w, h))
        if len(ts) < 10:
            continue
        ts_a, pos_a = np.asarray(ts), np.asarray(pos)
        scale = statistics.median(sc)
        ms = movements(ts_a, pos_a, scale)
        for i, m in enumerate(ms):
            prev = ms[i - 1] if i else None
            t_start = ts_a[m["a"]]
            win = (ts_a >= t_start - 3e9) & (ts_a <= t_start)
            home = float(np.median(pos_a[win])) / scale
            start, end = pos_a[m["a"]] / scale, pos_a[m["b"]] / scale
            sign = m["sign"]
            mean = m["amp"] / max(m["dur"], 0.03)
            row = {
                "y": int(sign == want),
                "amp": m["amp"],
                "dur": m["dur"],
                "mean": mean,
                "peak": m["peak"],
                "p_amp": prev["amp"] if prev else 0.0,
                "p_dur": prev["dur"] if prev else 0.0,
                "p_mean": prev["amp"] / max(prev["dur"], 0.03) if prev else 0.0,
                "p_peak": prev["peak"] if prev else 0.0,
                "gap": (t_start - ts_a[prev["b"]]) / 1e9 if prev else 3.0,
                "rel_start": (start - home) * sign,
                "rel_end": (end - home) * sign,
            }
            row["speed_ratio"] = np.log((mean + 0.1) / (row["p_mean"] + 0.1))
            row["amp_ratio"] = np.log((m["amp"] + 0.1) / (row["p_amp"] + 0.1))
            out.append(row)
    return out


def fit(x: np.ndarray, y: np.ndarray, l2: float = 1.0, steps: int = 4000) -> np.ndarray:
    w = np.zeros(x.shape[1])
    for _ in range(steps):
        p = 1 / (1 + np.exp(-x @ w))
        grad = x.T @ (p - y) / len(y) + l2 * np.r_[0, w[1:]] / len(y)
        w -= 0.5 * grad
    return w


def design(rows: list[dict], mu=None, sd=None):  # type: ignore[no-untyped-def]
    x = np.asarray([[r[f] for f in FEATURES] for r in rows], dtype=float)
    if mu is None:
        mu, sd = x.mean(0), x.std(0) + 1e-9
    return np.c_[np.ones(len(x)), (x - mu) / sd], mu, sd


def main() -> int:
    right, left = (samples(p) for p in SETS["dev14"])
    results = {}
    for name, train, test in (
        ("train right, test left", right, left),
        ("train left, test right", left, right),
    ):
        xtr, mu, sd = design(train)
        ytr = np.asarray([r["y"] for r in train])
        xte, _, _ = design(test, mu, sd)
        yte = np.asarray([r["y"] for r in test])
        w = fit(xtr, ytr)
        acc = float(((1 / (1 + np.exp(-xte @ w)) > 0.5) == yte).mean())
        # reference: the movement is a stroke when it is faster than the previous one
        ref = np.asarray([r["speed_ratio"] > 0 for r in test]) == yte
        results[name] = {
            "n_train": len(train),
            "n_test": len(test),
            "logistic": round(acc, 3),
            "speed_rule": round(float(ref.mean()), 3),
        }
        top = sorted(zip(FEATURES, w[1:], strict=True), key=lambda t: -abs(t[1]))[:5]
        results[name]["top_features"] = [(f, round(float(v), 2)) for f, v in top]
        print(name, results[name])
    (ROOT / "reports" / "b14" / "learned_stroke_return.json").write_text(
        json.dumps(results, indent=1), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
