"""Gaze filters and estimators on synthetic viewing sequences (Brief 011, CP 67.5).

Each synthetic subject (``gaze_simulator.py``) is calibrated (9 targets), then "watches" a
sequence of fixations (0.3-0.9 s at random screen points, instantaneous saccades, 3 % blinks)
at 15 observations per second - the face worker's rate. Every estimator x filter combination
is scored on:

* steady error: filtered point vs the true fixation point, from 250 ms after the fixation
  started;
* jitter: spread (RMS distance from its own mean) of the filtered point in the same part of
  each fixation;
* transition latency: time after a saccade until the filtered point is within 150 px of the
  new target (``n/a`` if never within the fixation);
* overshoot: how far the filtered point passes the new target along the saccade direction.

**Synthetic data: compares filters and estimators; not human accuracy.**

Usage: python scripts/benchmark_gaze_filters.py --json reports/b11_gaze_filters.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import benchmark_gaze as bg
from gaze_simulator import Noise, Pose, Setup, Simulator
from interactive_scrolling.gaze import calibration as cal
from interactive_scrolling.gaze import filters as gf
from interactive_scrolling.gaze.features import extract
from interactive_scrolling.gaze.models import PhysicalModel, RidgeModel

RATE = 15.0


def filters() -> dict[str, gf._Base]:
    return {
        "none": gf.NoFilter(),
        "EMA 0.15 s": gf.EmaFilter(tau_s=0.15),
        "EMA 0.30 s": gf.EmaFilter(tau_s=0.30),
        "median 7": gf.MedianFilter(size=7),
        "One Euro": gf.OneEuroFilter(),
        "Kalman CV": gf.KalmanFilter(),
        "fixation-adaptive": gf.FixationFilter(),
        "fixation-adaptive (jump 350)": gf.FixationFilter(jump_px=350),
        "fixation-adaptive (no small-jump rule)": gf.FixationFilter(small_jump=99.0),
        "fixation-adaptive (fixed thresholds)": gf.FixationFilter(noise_scale=False),
    }


def sequence(sim: Simulator, rng: np.random.Generator, n_fix: int = 40):
    """[(t, true point, fixation index, features)]"""
    s = sim.setup
    out = []
    t = 0.0
    for k in range(n_fix):
        point = (rng.uniform(0.1, 0.9) * s.screen_w_px, rng.uniform(0.1, 0.9) * s.screen_h_px)
        duration = rng.uniform(0.3, 0.9)
        end = t + duration
        while t < end:
            pose = Pose(
                head_x_cm=rng.normal(0, 0.4),
                head_y_cm=12 + rng.normal(0, 0.3),
                distance_cm=55 + rng.normal(0, 0.5),
                yaw_deg=rng.normal(0, 1.0),
                pitch_deg=rng.normal(0, 1.0),
                openness=0.2 if rng.random() < 0.03 else 1.0,
            )
            f = extract(sim.observe(point, pose), s.image_h / s.image_w)
            out.append((t, point, k, f))
            t += 1 / RATE
    return out


def score(seq, predictions) -> dict:  # type: ignore[no-untyped-def]
    steady, jitter, latency, overshoot, unknown = [], [], [], [], 0
    by_fix: dict[int, list] = {}
    for (t, truth, k, _), p in zip(seq, predictions, strict=True):
        by_fix.setdefault(k, []).append((t, truth, p))
    previous_truth = None
    for _k, rows in sorted(by_fix.items()):
        t0 = rows[0][0]
        truth = rows[0][1]
        late = [p for t, _, p in rows if t - t0 >= 0.25 and p is not None]
        unknown += sum(1 for _, _, p in rows if p is None)
        for p in late:
            steady.append(math.dist(p, truth))
        if len(late) >= 3:
            arr = np.array(late)
            jitter.append(float(np.sqrt(np.mean(np.sum((arr - arr.mean(axis=0)) ** 2, axis=1)))))
        if previous_truth is not None:
            reached = next(
                (t - t0 for t, _, p in rows if p is not None and math.dist(p, truth) <= 150), None
            )
            if reached is not None:
                latency.append(reached)
            d = np.array(truth) - np.array(previous_truth)
            norm = np.linalg.norm(d)
            if norm > 300:
                unit = d / norm
                beyond = [
                    float(np.dot(np.array(p) - np.array(truth), unit)) for _, _, p in rows if p
                ]
                overshoot.append(max([0.0, *beyond]))
        previous_truth = truth
    n_saccades = len(by_fix) - 1
    return {
        "steady_median_px": round(float(np.median(steady)), 1) if steady else None,
        "jitter_median_px": round(float(np.median(jitter)), 1) if jitter else None,
        "latency_median_s": round(float(np.median(latency)), 3) if latency else None,
        "reached_share": round(len(latency) / max(1, n_saccades), 2),
        "overshoot_median_px": round(float(np.median(overshoot)), 1) if overshoot else None,
        "unknown_share": round(unknown / len(seq), 3),
    }


def run(noise: Noise) -> dict:
    results: dict[str, dict[str, list[dict]]] = {}
    for k, subject in enumerate(bg.SUBJECTS):
        rng = np.random.default_rng(200 + k)
        setup = Setup()
        sim = Simulator(setup, subject, replace(noise, seed=k))
        calib = bg.collect(sim, cal.CALIBRATION_POINTS, Pose(), rng)
        kept, _ = cal.clean(calib)
        f, t, g = cal.arrays(kept)
        models = {
            "P physical ray": PhysicalModel(px_per_cm=setup.screen_w_px / setup.screen_w_cm),
            "B affine": RidgeModel(position=False),
        }
        seq = sequence(sim, rng)
        models["P physical ray + head smoothing"] = PhysicalModel(
            px_per_cm=setup.screen_w_px / setup.screen_w_cm
        )
        models["B affine + head smoothing"] = RidgeModel(position=False)
        for name, model in models.items():
            model.fit(f, t, g)
            smoother = gf.HeadSmoother() if "head smoothing" in name else None
            raw = []
            for time, _, _, feat in seq:
                if feat is None or not feat.valid:
                    raw.append(None)
                    continue
                if smoother is not None:
                    feat = smoother.update(time, feat)
                raw.append(model.predict(feat))
            for fname, filt in filters().items():
                filt.reset()
                out = [filt.update(time, p) for (time, _, _, _), p in zip(seq, raw, strict=True)]
                results.setdefault(f"{name} | {fname}", {}).setdefault("rows", []).append(
                    score(seq, out)
                )
    summary = {}
    for key, value in results.items():
        rows = value["rows"]
        summary[key] = {
            metric: (
                round(float(np.median([r[metric] for r in rows if r[metric] is not None])), 3)
                if any(r[metric] is not None for r in rows)
                else None
            )
            for metric in rows[0]
        }
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    report = {}
    for label, noise in (("default noise", Noise()), ("low noise", Noise(0.3, 0.4, 0.75))):
        summary = run(noise)
        report[label] = summary
        print(f"== {label} (synthetic)")
        for key, m in summary.items():
            print(
                f"   {key:46s} steady {m['steady_median_px']:6.1f}  "
                f"jitter {m['jitter_median_px']:6.1f}"
                f"  latency {m['latency_median_s']}  reached {m['reached_share']}"
                f"  overshoot {m['overshoot_median_px']}  unknown {m['unknown_share']}"
            )
    if args.json:
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
