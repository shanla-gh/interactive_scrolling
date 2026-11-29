"""Evaluate gaze diagnostic recordings (``record_gaze.py``): Brief 011 engine vs Engine 2.0.

Each recording's calibration pass (dots + head sweep) fits the estimators; every other pass only
scores them, so the numbers are not training errors. Per estimator:

* evaluation / corners: fixation-level error (mean per dot), horizontal and vertical error and
  bias, 3 x 3 screen regions, vertical thirds, coverage;
* short (protocol 2): the same inside the 9:16 rectangle, in Short units, with the three
  vertical video regions and the 3 x 3 video grid;
* the live engine replayed at the app's face rate (15 per second): the share of observations
  with a shown point, its error and jitter in every pass (transitions, head moving, blinks,
  looking away, return, distance);
* with ``features_hi`` (protocol 2): Engine 2.0 also on the 1280-pixel face-model input.

Usage: python scripts/evaluate_gaze_recording.py recordings/gaze/gaze_<id>.json [...]
       [--json out.json]

The full comparison of all candidate estimators, filters and calibration strategies is
``scripts/gaze_research_012.py``. Output contains only aggregate numbers.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import gaze_research_012 as research
from interactive_scrolling.gaze import calibration as cal
from interactive_scrolling.gaze.axis_model import AxisModel

ENGINE2 = "Engine 2.0"
BRIEF011 = "Brief 011 physical ray"


def _short(est: research.Estimator, rec: research.Recording, rect: list[float]) -> dict:
    rows = [o for o in rec.seg("short") if o.since >= research.SETTLE_S and o.target]
    if not rows:
        return {}
    pred = research.predict_obs(est, rows)
    truth = np.array([o.target for o in rows], dtype=float)
    fp, ft = [], []
    for step in sorted({o.step for o in rows}):
        sel = np.array([o.step == step for o in rows]) & ~np.isnan(pred).any(axis=1)
        if sel.sum() >= 3:
            fp.append(pred[sel].mean(axis=0))
            ft.append(truth[sel][0])
    return cal.metrics(np.array(fp), np.array(ft), rec.size, tuple(rect))  # type: ignore[arg-type]


def evaluate(data: dict, path: Path | None = None) -> dict:
    rec = research.from_data(data, path or Path("recording.json"))
    out: dict = {
        "session": rec.session,
        "complete": data.get("complete"),
        "protocol": data.get("protocol", 1),
        "inventory": research.inventory(rec),
        "models": {},
    }
    estimators = {
        BRIEF011: research.B11Physical(),
        ENGINE2: research.Wrapped(ENGINE2, lambda r: AxisModel(sweep_group=research.SWEEP)),
    }
    for name, est in estimators.items():
        report = research.evaluate_estimator(est, rec)
        model = est.m  # type: ignore[attr-defined]
        report["engine_replay"] = research.engine_replay(model, rec, legacy=name == BRIEF011)
        if data.get("short_rect"):
            report["short"] = _short(est, rec, data["short_rect"])
        if isinstance(model, AxisModel):
            report["inputs"] = model.inputs
        out["models"][name] = report
    if any(s.get("features_hi") for s in data["samples"]):
        hi = dict(data)
        hi["samples"] = [{**s, "features": s.get("features_hi")} for s in data["samples"]]
        rec_hi = research.from_data(hi, path or Path("recording.json"))
        est = research.Wrapped(ENGINE2, lambda r: AxisModel(sweep_group=research.SWEEP))
        report = research.evaluate_estimator(est, rec_hi)
        if data.get("short_rect"):
            report["short"] = _short(est, rec_hi, data["short_rect"])
        out["models"][ENGINE2 + " (1280-pixel face input)"] = report
    return out


def _line(name: str, m: dict) -> str:
    fx = m["evaluation"]["fixation"]
    replay = m.get("engine_replay", {})
    short = m.get("short", {})
    parts = [
        f"   {name:38s} evaluation {fx.get('median_px')} px "
        f"(x {fx.get('x_median_abs_px')}, y {fx.get('y_median_abs_px')}; "
        f"bias {fx.get('x_bias_px')}/{fx.get('y_bias_px')}), "
        f"vertical thirds {fx.get('vertical_thirds')}, 3x3 {fx.get('region_3x3')}, "
        f"coverage {m['evaluation']['per_sample'].get('coverage')}; "
        f"corners {m['corners']['fixation'].get('median_px')} px"
    ]
    if short:
        parts.append(
            f"     Short: {short.get('video_relative_median')} of the Short, video thirds "
            f"{short.get('video_vertical_thirds_accuracy')}, video 3x3 "
            f"{short.get('video_region_3x3_accuracy')} (n {short.get('video_samples')})"
        )
    for seg in ("transitions", "head_moves_eyes_fixed", "blinks", "look_away", "distance_far"):
        r = replay.get(seg)
        if r:
            err = r.get("shown_median_error_px")
            err_text = "" if err is None or math.isnan(err) else f", error {err} px"
            parts.append(f"     live {seg}: shown {r['shown_share']:.0%}{err_text}")
    return "\n".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("recordings", nargs="+", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    reports = [evaluate(json.loads(p.read_text(encoding="utf-8")), p) for p in args.recordings]
    for report in reports:
        inv = report["inventory"]
        print(
            f"== {report['session']} ({'complete' if report['complete'] else 'incomplete'}, "
            f"protocol {report['protocol']}, {inv['duration_s']} s, {inv['rate_hz']}/s): "
            f"{inv['note']}"
        )
        for name, m in report["models"].items():
            print(_line(name, m))
    if args.json:
        args.json.write_text(json.dumps(reports, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
