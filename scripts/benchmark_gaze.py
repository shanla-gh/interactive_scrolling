"""Gaze estimator development benchmark on synthetic observations (Brief 011, M67/M68).

For several synthetic subjects (``gaze_simulator.py``: different kappa, eyeball size, eyelid
behaviour, landmark noise) a calibration pass (9 targets, 15 observations per second, 1.6 s
per target with the first 0.6 s skipped, slight natural head sway) fits each candidate
estimator; a separate evaluation pass (12 different targets) scores it under one condition:

* still - the same position as during calibration;
* moved - the head 5 cm to the side and 3 cm lower;
* turned - the head turned 12 degrees while the eyes stay on the targets;
* far - 70 cm instead of 55 cm;
* camera_side - camera 18 cm right of the screen centre (in both passes);
* low_light - three times the landmark and head-angle noise;
* half_closed - eyes 55 % open.

**Synthetic data only: these numbers compare candidates and check the mathematics; they are
not human accuracy.** Metrics: ``gaze/calibration.metrics`` (pixels on a 1920 x 1080 screen;
a centred 9:16 Short of 1,066 px height as the video rectangle).

Usage: python scripts/benchmark_gaze.py --json reports/b11_gaze_benchmark.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gaze_simulator import Noise, Pose, Setup, Simulator, Subject
from interactive_scrolling.gaze import calibration as cal
from interactive_scrolling.gaze.features import extract
from interactive_scrolling.gaze.models import (
    BinocularModel,
    GeometricModel,
    PhysicalModel,
    RegionModel,
    RidgeModel,
)

RATE = 15.0
VIDEO_RECT = (660.0, 7.0, 600.0, 1066.0)
SUBJECTS = (
    Subject(),
    Subject(kappa_yaw_deg=3.0, kappa_pitch_deg=-1.0, eyeball_radius_cm=1.05),
    Subject(kappa_yaw_deg=6.5, kappa_pitch_deg=2.5, eyeball_radius_cm=1.25, lid_follow=0.6),
    Subject(kappa_yaw_deg=4.0, kappa_pitch_deg=0.0, eye_depth_cm=1.1, lid_follow=0.25),
    Subject(kappa_yaw_deg=5.5, kappa_pitch_deg=1.0, eyeball_radius_cm=1.2, lid_follow=0.5),
)
CONDITIONS = ("still", "moved", "turned", "far", "camera_side", "low_light", "half_closed")


def collect(
    sim: Simulator,
    points: tuple[tuple[float, float], ...],
    base: Pose,
    rng: np.random.Generator,
    hold_s: float = cal.HOLD_S,
    turn_deg: float = 0.0,
) -> list[cal.Sample]:
    s = sim.setup
    samples = []
    n = round((hold_s - cal.SETTLE_S) * RATE)
    for index, (u, v) in enumerate(points):
        target = (u * s.screen_w_px, v * s.screen_h_px)
        for _ in range(n):
            pose = replace(
                base,
                head_x_cm=base.head_x_cm + rng.normal(0, 0.4),
                head_y_cm=base.head_y_cm + rng.normal(0, 0.3),
                distance_cm=base.distance_cm + rng.normal(0, 0.5),
                yaw_deg=base.yaw_deg + turn_deg * (1 if index % 2 else -1) + rng.normal(0, 1.0),
                pitch_deg=base.pitch_deg + rng.normal(0, 1.0),
            )
            samples.append(
                cal.Sample(index, target, extract(sim.observe(target, pose), s.image_h / s.image_w))
            )
    return samples


def head_sweep(
    sim: Simulator, base: Pose, rng: np.random.Generator, group: int
) -> list[cal.Sample]:
    """Calibration step: look at the centre dot while moving the head slowly (about 2.5 s):
    side to side, up and down, turning left and right, a little nearer and further."""
    s = sim.setup
    target = (0.5 * s.screen_w_px, 0.5 * s.screen_h_px)
    out = []
    n = int(2.5 * RATE)
    for i in range(n):
        phase = 2 * np.pi * i / n
        pose = replace(
            base,
            head_x_cm=base.head_x_cm + 5 * np.sin(phase),
            head_y_cm=base.head_y_cm + 3 * np.sin(2 * phase),
            distance_cm=base.distance_cm + 6 * np.cos(phase),
            yaw_deg=base.yaw_deg + 10 * np.sin(phase + 1.0) + rng.normal(0, 1.0),
            pitch_deg=base.pitch_deg + 6 * np.sin(2 * phase + 0.5) + rng.normal(0, 1.0),
        )
        out.append(
            cal.Sample(group, target, extract(sim.observe(target, pose), s.image_h / s.image_w))
        )
    return out


def condition_setup(name: str) -> tuple[Setup, Noise, Pose, Pose, float]:
    """(setup, noise, calibration pose, evaluation pose, head turn during evaluation)."""
    setup, noise = Setup(), Noise()
    calib = Pose()
    evaluation = Pose()
    turn = 0.0
    if name == "moved":
        evaluation = Pose(head_x_cm=5.0, head_y_cm=15.0)
    elif name == "turned":
        turn = 12.0
    elif name == "far":
        evaluation = Pose(distance_cm=70.0)
    elif name == "camera_side":
        setup = Setup(camera_x_cm=18.0)
        calib = evaluation = Pose(head_x_cm=-18.0)
    elif name == "low_light":
        noise = Noise(landmark_px=1.8, iris_px=2.4, head_deg=4.5)
    elif name == "half_closed":
        evaluation = Pose(openness=0.55)
    return setup, noise, calib, evaluation, turn


def candidates(setup: Setup) -> dict[str, object]:
    return {
        "P physical ray": PhysicalModel(px_per_cm=setup.screen_w_px / setup.screen_w_cm),
        "A geometric": GeometricModel(),
        "B affine": RidgeModel(position=False),
        "B+ affine+position": RidgeModel(position=True),
        "C quadratic+position": RidgeModel(position=True, quadratic=True),
        "binocular affine+position": BinocularModel(position=True),
        "D region": RegionModel(),
    }


failures: dict[str, int] = {}
SWEEP = False


def run(conditions: tuple[str, ...]) -> dict:
    results: dict = {}
    for condition in conditions:
        setup, noise, calib_pose, eval_pose, turn = condition_setup(condition)
        per_model: dict[str, list[dict]] = {}
        for k, subject in enumerate(SUBJECTS):
            rng = np.random.default_rng(100 + k)
            sim = Simulator(setup, subject, replace(noise, seed=k))
            cal_samples = collect(sim, cal.CALIBRATION_POINTS, calib_pose, rng)
            if SWEEP:
                cal_samples += head_sweep(sim, calib_pose, rng, len(cal.CALIBRATION_POINTS))
            eval_samples = collect(sim, cal.EVALUATION_POINTS, eval_pose, rng, turn_deg=turn)
            grid = tuple(
                (px / setup.screen_w_px, py / setup.screen_h_px)
                for px, py in cal.video_grid(
                    VIDEO_RECT,
                    tuple((u * 1920.0, v * 1080.0) for u, v in cal.CALIBRATION_POINTS),
                )
            )
            grid_samples = collect(sim, grid, eval_pose, rng, turn_deg=turn)
            kept, _ = cal.clean(cal_samples)
            kept = [s for s in kept if s.target < len(cal.CALIBRATION_POINTS)] + [
                s
                for s in cal_samples
                if s.target >= len(cal.CALIBRATION_POINTS) and s.features and s.features.valid
            ]
            f_cal, t_cal, g_cal = cal.arrays(kept)
            five = [
                s
                for s in kept
                if s.target < len(cal.CALIBRATION_POINTS)
                and cal.CALIBRATION_POINTS[s.target] in cal.FIVE_POINTS
            ]
            f_eval = [s.features for s in eval_samples]
            t_eval = np.array([s.point_px for s in eval_samples])
            screen = (setup.screen_w_px, setup.screen_h_px)

            def score(  # type: ignore[no-untyped-def]
                model,
                f_eval=f_eval,
                t_eval=t_eval,
                screen=screen,
                eval_samples=eval_samples,
                grid_samples=grid_samples,
            ) -> dict:
                rows = []
                for f in f_eval:
                    point = model.predict(f) if f is not None and f.valid else None
                    rows.append(point if point is not None else (np.nan, np.nan))
                pred = np.array(rows, dtype=float)
                per_sample = cal.metrics(pred, t_eval, screen, VIDEO_RECT)
                # Fixation level: what a filtered marker settles on (mean per target).
                groups = np.array([s.target for s in eval_samples])
                fix_pred, fix_truth = [], []
                for g in np.unique(groups):
                    sel = (groups == g) & ~np.isnan(pred).any(axis=1)
                    if sel.sum() >= 3:
                        fix_pred.append(pred[sel].mean(axis=0))
                        fix_truth.append(t_eval[groups == g][0])
                fix = cal.metrics(np.array(fix_pred), np.array(fix_truth), screen, VIDEO_RECT)
                per_sample.update({f"fix_{k}": v for k, v in fix.items()})
                # Video grid: 3 x 3 regions of the Short, fixation level.
                vg_pred, vg_truth = [], []
                for g in range(9):
                    rows_g = [
                        model.predict(s.features)
                        for s in grid_samples
                        if s.target == g and s.features is not None and s.features.valid
                    ]
                    rows_g = [r for r in rows_g if r is not None]
                    if len(rows_g) >= 3:
                        vg_pred.append(np.mean(rows_g, axis=0))
                        vg_truth.append(
                            grid_samples[[s.target for s in grid_samples].index(g)].point_px
                        )
                vg = cal.metrics(np.array(vg_pred), np.array(vg_truth), screen, VIDEO_RECT)
                per_sample["videogrid_region_accuracy"] = vg.get("video_region_3x3_accuracy")
                per_sample["videogrid_median_video_rel"] = vg.get("video_relative_median")
                per_sample["videogrid_inside"] = vg.get("inside_video_accuracy")
                return per_sample

            if len({s.target for s in kept}) < cal.MIN_TARGETS:
                failures[condition] = failures.get(condition, 0) + 1
                continue
            for name, model in candidates(setup).items():
                model.fit(f_cal, t_cal, g_cal)  # type: ignore[attr-defined]
                per_model.setdefault(name, []).append(score(model))
            try:
                auto, info = cal.fit(kept)
            except ValueError:
                failures[condition] = failures.get(condition, 0) + 1
                continue
            per_model.setdefault("auto (CV-selected)", []).append(
                score(auto) | {"family": info["family"]}
            )
            f5, t5, g5 = cal.arrays(five)
            five_model = RidgeModel(position=True)
            five_model.fit(f5, t5, g5)
            per_model.setdefault("B+ 5-point calibration", []).append(score(five_model))
        results[condition] = {name: summarize(rows) for name, rows in per_model.items()}
        results[condition]["calibration_failed_subjects"] = failures.get(condition, 0)
    return results


def summarize(rows: list[dict]) -> dict:
    keys = (
        "median_px",
        "p90_px",
        "region_3x3_accuracy",
        "inside_video_accuracy",
        "video_region_3x3_accuracy",
        "unknown_share",
        "fix_median_px",
        "fix_p90_px",
        "fix_region_3x3_accuracy",
        "fix_inside_video_accuracy",
        "fix_video_region_3x3_accuracy",
        "videogrid_region_accuracy",
        "videogrid_median_video_rel",
        "videogrid_inside",
    )
    out = {}
    for key in keys:
        values = [r[key] for r in rows if r.get(key) is not None]
        if values:
            out[key] = round(float(np.median(values)), 3)
    families = [r["family"] for r in rows if "family" in r]
    if families:
        out["families"] = families
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--conditions", default=",".join(CONDITIONS))
    parser.add_argument("--json", type=Path)
    parser.add_argument(
        "--head-sweep", action="store_true", help="add the head-movement calibration step"
    )
    args = parser.parse_args()
    global SWEEP
    SWEEP = args.head_sweep
    results = run(tuple(args.conditions.split(",")))
    for condition, models in results.items():
        print(f"== {condition} (synthetic)")
        print(
            f"   calibration failed for {models.pop('calibration_failed_subjects')} of 5 subjects"
        )
        for name, m in models.items():
            print(
                f"   {name:28s} median {m.get('median_px', float('nan')):7.1f} px  "
                f"p90 {m.get('p90_px', float('nan')):7.1f}  "
                f"region {m.get('region_3x3_accuracy', 0):.2f}  "
                f"in-video {m.get('inside_video_accuracy', 0):.2f}  "
                f"video-region {m.get('video_region_3x3_accuracy', 0):.2f}  "
                f"unknown {m.get('unknown_share', 0):.2f}  | fixation: median "
                f"{m.get('fix_median_px', float('nan')):6.1f} "
                f"region {m.get('fix_region_3x3_accuracy', 0):.2f} "
                f"in-video {m.get('fix_inside_video_accuracy', 0):.2f} "
                f"video-region {m.get('fix_video_region_3x3_accuracy', 0):.2f}"
                f" | video grid: region {m.get('videogrid_region_accuracy') or 0:.2f} "
                f"error {m.get('videogrid_median_video_rel') or 0:.2f} of video "
                f"inside {m.get('videogrid_inside') or 0:.2f}"
            )
    if args.json:
        args.json.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
