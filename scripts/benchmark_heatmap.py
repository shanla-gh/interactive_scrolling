"""Heatmap behaviour and gaze display cost (Brief 011, HEATMAP_BENCHMARK_011).

Deterministic checks and timings with scripted or simulated input; no person, no camera:

* accumulation: time weighting (2 s at A + 1 s at B gives about 2/3 : 1/3), frame-rate
  independence (15 vs 30 observations per second), ``short`` reset on a new Short, ``recent``
  half-life, participant-normalized combination (60 s vs 6 s of data count equally);
* noise: how far the heatmap peak lands from a fixation when the estimate scatters with a
  given video-relative error;
* cost: ``Heatmap.add``, normalization, combination, colouring, the heat image, the whole
  ``GazeLayer.paint`` per view at two sizes, and the gaze engine per observation (synthetic
  face from ``gaze_simulator.py`` with a calibration fitted on synthetic samples).

Usage: python scripts/benchmark_heatmap.py --json reports/b11_heatmap.json
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402

from interactive_scrolling.gaze import heatmap as hm  # noqa: E402


def mass_near(heat: hm.Heatmap, u: float, v: float, radius: float = 0.12) -> float:
    share = heat.share()
    xs = (np.arange(hm.COLS) + 0.5) / hm.COLS
    ys = (np.arange(hm.ROWS) + 0.5) / hm.ROWS
    mask = ((xs[None, :] - u) ** 2 + ((ys[:, None] - v) * 16 / 9) ** 2) <= radius**2
    return float(share[mask].sum())


def feed(heat: hm.Heatmap, t0: float, seconds: float, u: float, v: float, hz: float) -> float:
    t = t0
    for _ in range(round(seconds * hz)):
        t += 1 / hz
        heat.add(t, u, v)
    return t


def behaviour() -> dict:
    out: dict = {}
    a, b = (0.5, 0.25), (0.5, 0.75)
    heat = hm.Heatmap()
    t = feed(heat, 0.0, 2.0, *a, hz=15)
    feed(heat, t, 1.0, *b, hz=15)
    ra, rb = mass_near(heat, *a), mass_near(heat, *b)
    out["time_weighting_A_share_of_A_plus_B"] = round(ra / (ra + rb), 3)  # expected about 0.667
    h15, h30 = hm.Heatmap(), hm.Heatmap()
    feed(h15, 0.0, 3.0, *a, hz=15)
    feed(h30, 0.0, 3.0, *a, hz=30)
    out["frame_rate_independence_max_share_diff"] = float(
        np.abs(h15.share() - h30.share()).max().round(6)
    )
    out["frame_rate_independence_total_s"] = [round(h15.total_s, 2), round(h30.total_s, 2)]
    short = hm.Heatmap(mode="short")
    short.set_context("one")
    feed(short, 0.0, 2.0, *a, hz=15)
    out["short_reset_on_new_short"] = bool(short.set_context("two") and short.total_s == 0)
    recent = hm.Heatmap(mode="recent")
    t = feed(recent, 0.0, 5.0, *a, hz=15)
    before = recent.grid.sum() * mass_near(recent, *a)
    feed(recent, t, hm.HALF_LIFE_S, *b, hz=15)
    after = recent.grid.sum() * mass_near(recent, *a)
    out["recent_A_left_after_one_half_life"] = round(after / before, 3)  # about 0.5
    me, friend = hm.Heatmap(), hm.Heatmap()
    feed(me, 0.0, 60.0, *a, hz=15)
    feed(friend, 0.0, 6.0, *b, hz=10)
    both = hm.combined([me, friend])
    xs = (np.arange(hm.COLS) + 0.5) / hm.COLS
    ys = (np.arange(hm.ROWS) + 0.5) / hm.ROWS
    top = float(both[ys < 0.5].sum())
    out["combined_shares_me_friend_60s_vs_6s"] = [round(top, 3), round(1 - top, 3)]
    _ = xs
    rng = np.random.default_rng(11)
    noise: dict = {}
    for error in (0.05, 0.1, 0.15, 0.25):
        offsets = []
        for _ in range(30):
            heat = hm.Heatmap()
            heat.set_uncertainty(error)
            t = 0.0
            for _ in range(60):  # 4 s of a fixation at 15 Hz
                t += 1 / 15
                heat.add(t, 0.5 + rng.normal(0, error), 0.4 + rng.normal(0, error * 9 / 16))
            peak = hm.peak_cell(heat.grid)
            if peak is not None:
                offsets.append(math.dist(peak, (0.5, 0.4)))
        noise[f"error_{error}"] = {
            "median_peak_offset": round(statistics.median(offsets), 3),
            "sigma_used": round(max(hm.MIN_SIGMA, error), 3),
        }
    out["peak_offset_from_fixation_by_estimate_error"] = noise
    return out


def timed(fn, repeat: int) -> dict:  # type: ignore[no-untyped-def]
    times = []
    for _ in range(repeat):
        started = time.perf_counter()
        fn()
        times.append((time.perf_counter() - started) * 1000)
    times.sort()
    return {
        "median_ms": round(times[len(times) // 2], 4),
        "p95_ms": round(times[int(0.95 * len(times))], 4),
    }


def costs() -> dict:
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QGuiApplication, QImage, QPainter

    from interactive_scrolling.ui.gaze_layer import REMOTE_COLOUR, GazeLayer, Track

    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    _ = app
    out: dict = {}
    heat = hm.Heatmap()
    feed(heat, 0.0, 10.0, 0.5, 0.4, hz=15)
    clock = {"t": 10.0}

    def add() -> None:
        clock["t"] += 1 / 15
        heat.add(clock["t"], 0.5, 0.4)

    out["heatmap_add"] = timed(add, 2000)
    out["normalized"] = timed(heat.normalized, 2000)
    other = hm.Heatmap()
    feed(other, 0.0, 5.0, 0.3, 0.7, hz=10)
    out["combined"] = timed(lambda: hm.combined([heat, other]), 2000)
    grid = heat.normalized()
    out["colours_vectorized"] = timed(lambda: hm.colours(grid), 500)
    out["colour_per_cell_reference"] = timed(
        lambda: [[hm.colour(float(x)) for x in row] for row in grid], 50
    )
    layer = GazeLayer(view="point_heatmap")
    layer.remote = Track("Friend", REMOTE_COLOUR)
    now = 0.0
    for i in range(45):
        now = i / 15
        layer.local.add(now, 0.5 + 0.1 * math.sin(i / 5), 0.4, True)
        layer.remote.add(now, 0.3, 0.7, True)
        layer.heat_local.add(now, 0.5, 0.4)
        layer.heat_remote.add(now, 0.3, 0.7)

    def rebuild() -> None:
        layer.heat_local.version += 1
        layer.heat_image()

    out["heat_image_rebuild"] = timed(rebuild, 500)
    paint: dict = {}
    for size in ((470, 836), (1080, 1920)):
        image = QImage(size[0], size[1], QImage.Format.Format_ARGB32_Premultiplied)
        for view, heat_view in (
            ("point", "mine"),
            ("trail", "mine"),
            ("heatmap", "mine"),
            ("point_heatmap", "mine"),
            ("point_heatmap", "combined"),
        ):
            layer.view, layer.heatmap_view = view, heat_view
            painter = QPainter(image)

            def once(painter=painter, size=size) -> None:  # type: ignore[no-untyped-def]
                layer.heat_local.version += 1  # worst case: the heat image changed every paint
                layer.paint(painter, QRectF(0, 0, size[0], size[1]), now)

            paint[f"{size[0]}x{size[1]} {view}/{heat_view}"] = timed(once, 200)
            painter.end()
    out["layer_paint_worst_case_new_heat_image"] = paint
    return out


def engine_cost() -> dict | None:
    if not (ROOT / "models" / "face_landmarker.task").is_file():
        return None
    from gaze_simulator import Noise, Pose, Setup, Simulator
    from interactive_scrolling.gaze import calibration as cal
    from interactive_scrolling.gaze import calibration_store as store
    from interactive_scrolling.gaze.engine import GazeEngine, State
    from interactive_scrolling.gaze.features import extract
    from interactive_scrolling.ui.gaze_calibration import calibration_points
    from interactive_scrolling.ui.gaze_controller import fit_calibration

    setup = Setup()
    sim = Simulator(setup, noise=Noise(0.3, 0.4, 0.75, seed=3))
    aspect = setup.image_h / setup.image_w
    w, h = setup.screen_w_px, setup.screen_h_px
    samples = []
    for index, point in enumerate(calibration_points(w, h)):
        for _ in range(15):
            samples.append(cal.Sample(index, point, extract(sim.observe(point, Pose()), aspect)))
    info = store.ScreenInfo("sim", 0, 0, w, h, 1.0, setup.screen_w_cm * 10, setup.screen_h_cm * 10)
    calibration, _ = fit_calibration(
        samples, info, store.CameraInfo(0, setup.image_w, setup.image_h)
    )
    engine = GazeEngine(enabled=True)
    engine.set_calibration(calibration)
    faces = [sim.observe((w * 0.5, h * 0.4), Pose()) for _ in range(300)]
    times, tracking = [], 0
    for i, face in enumerate(faces):
        started = time.perf_counter()
        sample = engine.update(i / 15, face, aspect)
        times.append((time.perf_counter() - started) * 1000)
        tracking += sample.state == State.TRACKING
    times.sort()
    return {
        "observations": len(times),
        "tracking_share": round(tracking / len(times), 3),
        "median_ms": round(times[len(times) // 2], 4),
        "p95_ms": round(times[int(0.95 * len(times))], 4),
        "note": "feature extraction + physical-ray estimate + fixation filter per face result",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    report = {
        "grid": [hm.ROWS, hm.COLS],
        "behaviour": behaviour(),
        "cost": costs(),
        "engine": engine_cost(),
    }
    print(json.dumps(report, indent=2))
    if args.json:
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
