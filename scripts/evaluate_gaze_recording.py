"""Evaluate a gaze diagnostic recording (``record_gaze.py``) per condition (Brief 011).

The calibration segment (9 dots + head sweep) fits the estimators; every other segment only
scores them, so the numbers are not training errors:

* evaluation / corners: per-observation and fixation-level error (mean per dot), 3 x 3
  region accuracy;
* transitions: how long the filtered point needs to reach a new dot (within 150 px);
* head_moves_eyes_fixed: error while the head moves and the eyes stay on the dot;
* blinks: share of observations rejected as closed eyes, and how far the filtered point moved;
* look_away: share of observations without a gaze on the screen;
* return: time until the filtered point is back within 200 px of the dot;
* distance_far / distance_near: error after leaning back or in.

Usage: python scripts/evaluate_gaze_recording.py recordings/gaze/gaze_<id>.json [--json out.json]
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np

from interactive_scrolling.gaze import calibration as cal
from interactive_scrolling.gaze.features import from_dict
from interactive_scrolling.gaze.filters import default_filter
from interactive_scrolling.gaze.models import PhysicalModel, RidgeModel

SETTLE_S = cal.SETTLE_S


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def calibration_samples(data: dict) -> list[cal.Sample]:
    out = []
    for s in data["samples"]:
        if s["segment"] not in ("calibration", "calibration_sweep") or s["since_s"] < SETTLE_S:
            continue
        group = 9 if s["segment"] == "calibration_sweep" else s["step"]
        features = from_dict(s["features"]) if s["features"] else None
        out.append(cal.Sample(group, tuple(s["target"]), features))
    return out


def fit_models(data: dict) -> dict[str, object]:
    screen = data["screen"]
    samples = calibration_samples(data)
    kept, _ = cal.clean([s for s in samples if s.target < 9])
    sweep = [s for s in samples if s.target == 9 and s.features is not None and s.features.valid]
    f, t, g = cal.arrays(kept + sweep)
    px_per_cm = (
        screen["width"] / (screen["physical_width_mm"] / 10)
        if screen.get("physical_width_mm", 0) > 1
        else 37.8
    )
    models: dict[str, object] = {
        "physical ray": PhysicalModel(px_per_cm=px_per_cm),
        "affine": RidgeModel(position=False),
    }
    for model in models.values():
        model.fit(f, t, g)  # type: ignore[attr-defined]
    return models


def predict(model, features_dict):  # type: ignore[no-untyped-def]
    if not features_dict:
        return None
    f = from_dict(features_dict)
    if not f.valid:
        return None
    return model.predict(f)


def segment(data: dict, name: str) -> list[dict]:
    return [s for s in data["samples"] if s["segment"] == name]


def evaluate(data: dict) -> dict:
    screen = (data["screen"]["width"], data["screen"]["height"])
    models = fit_models(data)
    report: dict = {"session": data.get("session"), "complete": data.get("complete"), "models": {}}
    for name, model in models.items():
        out: dict = {}
        for seg in ("evaluation", "corners"):
            rows = [s for s in segment(data, seg) if s["since_s"] >= SETTLE_S]
            pred = np.array(
                [p if (p := predict(model, s["features"])) else (math.nan, math.nan) for s in rows],
                dtype=float,
            ).reshape(-1, 2)
            truth = np.array([s["target"] for s in rows], dtype=float).reshape(-1, 2)
            per = cal.metrics(pred, truth, screen)
            fp, ft = [], []
            for step in sorted({s["step"] for s in rows}):
                sel = np.array([s["step"] == step for s in rows]) & ~np.isnan(pred).any(axis=1)
                if sel.sum() >= 3:
                    fp.append(pred[sel].mean(axis=0))
                    ft.append(truth[sel][0])
            out[seg] = {
                "per_sample": per,
                "fixation": cal.metrics(np.array(fp), np.array(ft), screen),
            }
        out["transitions"] = transitions(model, segment(data, "transitions"))
        for seg in ("head_moves_eyes_fixed", "distance_far", "distance_near"):
            rows = segment(data, seg)
            errs = [
                math.dist(p, s["target"])
                for s in rows
                if s["target"] and (p := predict(model, s["features"]))
            ]
            out[seg] = {
                "median_px": round(float(np.median(errs)), 1) if errs else None,
                "valid_share": round(len(errs) / max(1, len(rows)), 3),
            }
        out["blinks"] = blinks(model, segment(data, "blinks"))
        rows = segment(data, "look_away")
        on_screen = 0
        for s in rows:
            p = predict(model, s["features"])
            if p is not None and 0 <= p[0] < screen[0] and 0 <= p[1] < screen[1]:
                on_screen += 1
        out["look_away"] = {"on_screen_share": round(on_screen / max(1, len(rows)), 3)}
        out["return"] = settle_time(model, segment(data, "return"), 200.0)
        report["models"][name] = out
    return report


def _filtered(model, rows):  # type: ignore[no-untyped-def]
    f = default_filter()
    return [(s, f.update(s["t"], predict(model, s["features"]))) for s in rows]


def transitions(model, rows) -> dict:  # type: ignore[no-untyped-def]
    latencies = []
    for step in sorted({s["step"] for s in rows}):
        part = [x for x in _filtered(model, rows) if x[0]["step"] == step]
        if not part:
            continue
        target = part[0][0]["target"]
        reached = next(
            (s["since_s"] for s, p in part if p is not None and math.dist(p, target) <= 150), None
        )
        if reached is not None:
            latencies.append(reached)
    steps = len({s["step"] for s in rows})
    return {
        "median_latency_s": round(float(np.median(latencies)), 3) if latencies else None,
        "reached_share": round(len(latencies) / max(1, steps), 2),
    }


def blinks(model, rows) -> dict:  # type: ignore[no-untyped-def]
    closed = sum(
        1 for s in rows if s["features"] and s["features"]["reason"] == "eyes closed or blinking"
    )
    points = [p for _, p in _filtered(model, rows) if p is not None]
    spread = 0.0
    if len(points) >= 2:
        arr = np.array(points)
        spread = float(np.max(np.linalg.norm(arr - arr.mean(axis=0), axis=1)))
    return {
        "closed_share": round(closed / max(1, len(rows)), 3),
        "filtered_max_move_px": round(spread, 1),
    }


def settle_time(model, rows, radius: float) -> dict:  # type: ignore[no-untyped-def]
    for s, p in _filtered(model, rows):
        if p is not None and s["target"] and math.dist(p, s["target"]) <= radius:
            return {"seconds": s["since_s"]}
    return {"seconds": None}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("recordings", nargs="+", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    reports = [evaluate(load(path)) for path in args.recordings]
    for report in reports:
        print(f"== {report['session']} ({'complete' if report['complete'] else 'incomplete'})")
        for name, out in report["models"].items():
            ev = out["evaluation"]["fixation"]
            print(
                f"   {name:13s} evaluation fixation median {ev.get('median_px')} px, "
                f"region {ev.get('region_3x3_accuracy')}; per sample "
                f"{out['evaluation']['per_sample'].get('median_px')} px; corners "
                f"{out['corners']['fixation'].get('median_px')} px; head moving "
                f"{out['head_moves_eyes_fixed']['median_px']} px; far "
                f"{out['distance_far']['median_px']} px; "
                f"near {out['distance_near']['median_px']} px; "
                f"transitions {out['transitions']}; blinks {out['blinks']}; "
                f"look away on screen {out['look_away']['on_screen_share']}; "
                f"return {out['return']}"
            )
    if args.json:
        args.json.write_text(json.dumps(reports, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
