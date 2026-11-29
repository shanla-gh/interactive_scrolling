# ruff: noqa: E501 - evidence text cards and chart titles are kept on one line each
"""Brief 013 evidence: charts from the measured results and a few synthetic UI captures.

Every chart is drawn from measurement files in ``reports/b13`` (lab, trace, camera probe,
media and performance benchmarks, gaze evaluation, embedded-player prototype). Frame-level
traces use the development gesture recordings (landmarks only, no images). UI captures are
**synthetic** (offline services, no camera, no person). Titles say which data each item uses.
Output goes to ``--out`` (``screenshots/brief013``, never committed) with an ``INDEX.md``.

Usage: python scripts/capture_013.py --out screenshots/brief013
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

import benchmark_motion as bm  # noqa: E402
from interactive_scrolling.config.settings import GestureSettings  # noqa: E402
from interactive_scrolling.gestures.calibration import bound_personal  # noqa: E402
from interactive_scrolling.gestures.engine import GestureEngine  # noqa: E402
from interactive_scrolling.gestures.recognizers import RecognizerOptions  # noqa: E402
from interactive_scrolling.motion.analyzer import MotionAnalyzer  # noqa: E402

R = ROOT / "reports" / "b13"
PERSONAL = {
    "swipe_min_speed_palms_s": 1.2,
    "swipe_up_distance_palms": 0.79,
    "swipe_down_distance_palms": 0.5,
    "swipe_horizontal_distance_palms": 0.8,
}
BASE = "E0 baseline (0.12.0b1)"
SEL = "SELECTED Motion 3.0 = E2i bounds + E1e partial memory"
INDEX: list[tuple[str, str]] = []


def load(name: str):  # type: ignore[no-untyped-def]
    path = R / name
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def save(fig, out: Path, name: str, note: str) -> None:  # type: ignore[no-untyped-def]
    fig.tight_layout()
    fig.savefig(out / name, dpi=110)
    plt.close(fig)
    INDEX.append((name, note))


def card(out: Path, name: str, title: str, lines: list[str], note: str) -> None:
    fig = plt.figure(figsize=(10, 0.9 + 0.32 * len(lines)))
    fig.text(0.02, 0.92, title, fontsize=13, weight="bold", va="top")
    for i, line in enumerate(lines):
        fig.text(0.02, 0.80 - i * (0.75 / max(len(lines), 1)), line, fontsize=10, va="top")
    save(fig, out, name, note)


# ---------------------------------------------------------------- frame-level traces


def trace(path: Path, label: str, settings: GestureSettings, options: RecognizerOptions):  # type: ignore[no-untyped-def]
    frames = json.loads(path.read_text(encoding="utf-8"))["frames"]
    analyzer, engine = MotionAnalyzer(), GestureEngine(settings, options)
    t0 = None
    xs, ys, events, rejections = [], [], [], []
    for frame in frames:
        tracking = bm.tracking_of(frame, False)
        out = engine.update(tracking, analyzer.update(tracking))
        if frame["label"] != label:
            continue
        t0 = frame["t_ns"] if t0 is None else t0
        t = (frame["t_ns"] - t0) / 1e9
        if tracking.hands:
            xs.append(t)
            ys.append(float(tracking.hands[0].landmarks[8][1]))
        for e in out.events:
            events.append((t, e.gesture.value))
        if out.rejection is not None and "swipe" in out.rejection.gesture.value:
            rejections.append((t, f"{out.rejection.gesture.value[12:]} {out.rejection.code}"))
    return xs, ys, events, rejections


def trace_chart(out: Path, name: str, title: str, path: Path, label: str, note: str) -> None:
    before = (replace(GestureSettings(), **PERSONAL), RecognizerOptions(partial_return=0.0))
    after = (bound_personal(replace(GestureSettings(), **PERSONAL)), RecognizerOptions())
    fig, axes = plt.subplots(2, 1, figsize=(12, 6.5), sharex=True)
    for ax, (settings, options), tag in zip(
        axes, (before, after), ("0.12.0b1", "0.13.0b1"), strict=False
    ):
        xs, ys, events, rejections = trace(path, label, settings, options)
        ax.plot(xs, ys, color="#555", lw=1)
        ax.invert_yaxis()
        for t, g in events:
            colour = "#2a7" if g.endswith("up") else "#c33" if g.endswith("down") else "#36c"
            ax.axvline(t, color=colour, lw=2)
            ax.text(t, min(ys or [0]), g.replace("index_swipe_", ""), color=colour, fontsize=8)
        for t, _r in rejections[:40]:
            ax.plot([t], [max(ys or [1])], "x", color="#999", ms=4)
        ax.set_title(
            f"{tag}, the Director's saved calibration: {sum(1 for _, g in events if g.endswith('up'))}"
            f" up, {sum(1 for _, g in events if g.endswith('down'))} down "
            f"(x = rejected candidates)",
            fontsize=10,
        )
        ax.set_ylabel("fingertip y (image)")
    axes[-1].set_xlabel("seconds in the segment")
    fig.suptitle(title)
    save(fig, out, name, note)


# ---------------------------------------------------------------- charts


def motion_charts(out: Path) -> None:
    lab = load("lab_final_detail.json") or {}
    rec = ROOT / "recordings"
    dev = rec / "gestures_20261126_054657.json"
    if dev.is_file():
        trace_chart(
            out,
            "01_failure_reproduction_ups_become_downs.png",
            "1. Failure reproduction: four prompted finger ups (development recording 053533)",
            rec / "gestures_20261126_053533.json",
            "swipe_up_x4",
            "real development recording replayed; the Director's calibration: 0.12 gives Down, 0.13 Up",
        )
        trace_chart(
            out,
            "02_frame_level_steady_ups.png",
            "2. Frame level: steady finger ups (054657) - correct before and after",
            dev,
            "point_up_x4",
            "real development recording replayed",
        )
        trace_chart(
            out,
            "03_frame_level_downward_returns.png",
            "3. Frame level: prompted downs and their returns (054657)",
            dev,
            "point_down_x4",
            "real development recording replayed",
        )
    feats = load("features.json") or {}
    if feats:
        for fname, title, keys in (
            (
                "04_finger_tracking_comparison.png",
                "4. Finger points: stroke amplitude / rest jitter",
                ["fingertip (8)", "index DIP (7)", "index PIP (6)", "fingertip - palm"],
            ),
            (
                "05_whole_hand_tracking_comparison.png",
                "5. Whole-hand points: stroke amplitude / rest jitter",
                ["index MCP (5)", "palm centre", "wrist (0)"],
            ),
        ):
            fig, ax = plt.subplots(figsize=(11, 4.5))
            names = list(feats)
            width = 0.8 / len(keys)
            for k, key in enumerate(keys):
                vals = [feats[n].get(key, {}).get("ratio", 0) for n in names]
                ax.bar([i + k * width for i in range(len(names))], vals, width, label=key)
            ax.set_xticks([i + 0.4 - width / 2 for i in range(len(names))])
            ax.set_xticklabels([n.replace("gestures_", "") for n in names], fontsize=8)
            ax.set_yscale("log")
            ax.set_ylabel("signal / noise ratio (log)")
            ax.legend(fontsize=8)
            ax.set_title(title + " (development recordings)")
            save(fig, out, fname, "real development recordings (landmarks)")
    card(
        out,
        "06_alternative_model_backend.png",
        "6. Alternative models and backends",
        [
            "Hand model: MediaPipe Hand Landmarker float16 v1 (unchanged).",
            "Not evaluated with data: a heavier model would change the minimum hardware;",
            "  Brief 013 requires a demonstrated gain and approval first.",
            "Camera backends: MSMF and DirectShow probed; every mode delivers about 30 fps",
            "  (60 / 120 claimed, not delivered) - see item 18.",
            "Tracked points compared instead (items 4 and 5): no single point is best everywhere.",
        ],
        "text card: what was and was not evaluated",
    )
    if lab:
        rows_b = lab[f"{BASE} | personal | recorded"]["rows"]
        rows_a = lab[f"{SEL} | personal | recorded"]["rows"]
        names = sorted(rows_b)
        fig, axes = plt.subplots(1, 3, figsize=(15, 5), sharey=True)
        for ax, field, title in zip(
            axes,
            ("correct", "wrong", "extra"),
            ("correct", "opposite direction (wrong)", "duplicates (extra)"),
            strict=False,
        ):
            ax.barh(
                [i + 0.2 for i in range(len(names))],
                [rows_b[n][field] for n in names],
                0.4,
                label="0.12.0b1",
            )
            ax.barh(
                [i - 0.2 for i in range(len(names))],
                [rows_a[n][field] for n in names],
                0.4,
                label="0.13.0b1",
            )
            ax.set_title(title, fontsize=10)
        axes[0].set_yticks(range(len(names)))
        axes[0].set_yticklabels([f"{n} (/{rows_b[n]['expected']})" for n in names], fontsize=8)
        axes[0].legend(fontsize=8)
        fig.suptitle(
            "13 / 15 / 16. Before / after per row, the Director's calibration (development data)"
        )
        save(
            fig,
            out,
            "13_15_16_before_after_rows.png",
            "development recordings; lab_final_detail.json",
        )
        dirs = {"up": "down", "down": "up", "left": "right", "right": "left"}

        def per_dir(key: str):  # type: ignore[no-untyped-def]
            v = lab[key]
            exp = dict.fromkeys(dirs, 0)
            cor, ext, fp, neg = dict(exp), dict(exp), dict(exp), dict(exp)
            for n, r in v["rows"].items():
                d = n.split()[-1]
                if d in dirs:
                    exp[d] += r["expected"]
                    cor[d] += r["correct"]
                    ext[d] += r["extra"]
                    fp[dirs[d]] += r["wrong"]
            for lab_name, n in v["negatives_by"].items():
                g = lab_name.split(":")[-1]
                if g in neg:
                    neg[g] += n
            rec_ = [cor[d] / exp[d] for d in dirs]
            pre = [cor[d] / max(1, cor[d] + ext[d] + fp[d] + neg[d]) for d in dirs]
            return rec_, pre

        fig, axes = plt.subplots(1, 2, figsize=(12, 4.5), sharey=True)
        for ax, idx, title in zip(axes, (0, 1), ("recall", "precision"), strict=False):
            for k, (key, tag) in enumerate(
                (
                    (f"{BASE} | personal | recorded", "0.12 personal"),
                    (f"{SEL} | personal | recorded", "0.13 personal"),
                    (f"{SEL} | default | recorded", "0.13 default"),
                )
            ):
                vals = per_dir(key)[idx]
                ax.bar([i + k * 0.27 for i in range(4)], vals, 0.27, label=tag)
            ax.axhline(0.95, color="#c33", ls="--", lw=1)
            ax.set_xticks([i + 0.27 for i in range(4)])
            ax.set_xticklabels(list(dirs))
            ax.set_title(f"{title} (target 0.95 dashed)")
        axes[0].legend(fontsize=8)
        fig.suptitle(
            "14. Per-direction recall and precision (development data, n = 20 / 30 / 14 / 14)"
        )
        save(fig, out, "14_precision_recall.png", "development recordings")
        fig, ax = plt.subplots(figsize=(10, 4))
        for key, tag in (
            (f"{BASE} | personal | recorded", "0.12 personal"),
            (f"{SEL} | personal | recorded", "0.13 personal"),
        ):
            negs = lab[key]["negatives_by"]
            ax.bar([tag], [sum(negs.values())], label=tag)
        ax.set_ylabel("commands in 249 s of negative activity")
        ax.set_title("12. Negative activity (development data; target 0 in >= 30 min)")
        save(fig, out, "12_negative_activity.png", "development recordings")
        fig, ax = plt.subplots(figsize=(10, 4))
        for key, tag in (
            (f"{BASE} | personal | recorded", "0.12 personal"),
            (f"{SEL} | personal | recorded", "0.13 personal"),
        ):
            ax.hist(lab[key]["confirm_all_s"], bins=25, alpha=0.5, label=tag)
        ax.set_xlabel("stroke duration + decision delay (s)")
        ax.legend()
        ax.set_title("17. Confirmation time distribution (development data, whole stroke included)")
        save(fig, out, "17_latency_distribution.png", "development recordings")
        fig, ax = plt.subplots(figsize=(11, 4.5))
        data = ("recorded", "fps20", "fps15", "drop10")
        for k, (cand, tag) in enumerate(((BASE, "0.12"), (SEL, "0.13"))):
            ax.bar(
                [i + k * 0.4 for i in range(4)],
                [lab[f"{cand} | personal | {d}"]["wrong"] for d in data],
                0.4,
                label=tag,
            )
        ax.set_xticks([i + 0.2 for i in range(4)])
        ax.set_xticklabels(data)
        ax.set_ylabel("wrong-direction commands")
        ax.legend()
        ax.set_title(
            "15. Wrong direction, personal calibration (fps20 / fps15 / drop10 are synthetic)"
        )
        save(
            fig, out, "15_wrong_direction_degradations.png", "development + synthetic degradations"
        )
    card(
        out,
        "07_11_synthetic_motion_cycle_tests.png",
        "7-11. Motion cycle, return suppression, reversal, flicks, repeats (SYNTHETIC tests)",
        [
            "tests/unit/test_gesture_engine.py - synthetic landmark streams, not physical accuracy:",
            "7/8  missed up (0.45 x distance) then natural return: 0.12 -> DOWN (the report); 0.13 -> no command",
            "9    deliberate down after a missed up (190 px): 0.12 Down; 0.13 Down",
            "10   slow pointing wind-up before an up flick: Up (the wind-up does not hide the flick)",
            "11   repeated ups with natural returns: one Up each",
            "Recorded data contains no missed-outward-then-return segment (MOTION_EXPERIMENTS_013 E1e).",
        ],
        "synthetic unit tests",
    )
    cam = load("camera_modes.json") or []
    if cam:
        fig, ax = plt.subplots(figsize=(11, 4))
        labels = [f"{c['requested']} {c.get('backend', '')}" for c in cam]
        ax.bar(range(len(cam)), [c.get("delivered_fps", 0) for c in cam])
        ax.set_xticks(range(len(cam)))
        ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
        ax.set_ylabel("delivered fps")
        ax.set_title("18. Camera capability: requested mode vs delivered frame rate (this webcam)")
        save(fig, out, "18_camera_capability.png", "real camera probe")
    card(
        out,
        "20_calibration_bounds.png",
        "20. Calibration behaviour (bounded personal calibration)",
        [
            "Director's saved calibration: up 0.79, down 0.50 palms, speed 1.2 palms/s",
            "After the v6 migration: up 0.79, down >= 0.79 / 1.2 = 0.66 palms, speed 1.8 palms/s",
            "Distance floor unchanged at 0.5 (0.7 would lock out short deliberate swipes: rejected).",
            "Notice 'SWIPE CALIBRATION ADJUSTED' once; reset: Practice and calibrate ->",
            "  Restore standard recognition. tests: test_calibration.py, test_settings_store.py",
        ],
        "unit-tested behaviour",
    )
    card(
        out,
        "21_independent_evaluation_status.png",
        "21. Independent evaluation status",
        [
            "Motion: NONE. All numbers are development recordings (tuned on in earlier briefs).",
            "  Brief 013 session ready: record_gestures.py --session 13 (+ --holdout H013-01).",
            "Gaze: one fresh protocol-2 recording (independent before the 0.25 gate was chosen on it).",
            "Two computers: not tested (not authorised).",
        ],
        "status",
    )


def gaze_charts(out: Path) -> None:
    ev = load("gaze_new_eval.json")
    if ev:
        models = ev[0]["models"]
        fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
        names = list(models)
        axes[0].bar(names, [models[n]["evaluation"]["fixation"]["median_px"] for n in names])
        axes[0].set_ylabel("fixation error median (px)")
        axes[1].bar(names, [models[n]["evaluation"]["fixation"]["vertical_thirds"] for n in names])
        axes[1].set_ylabel("vertical thirds correct (of 8)")
        for ax in axes:
            ax.tick_params(axis="x", labelsize=7, rotation=15)
        fig.suptitle("24. Gaze estimators on the Director's fresh protocol-2 recording (8 targets)")
        save(
            fig, out, "24_gaze_estimator_comparison.png", "real recording (aggregate numbers only)"
        )
    card(
        out,
        "22_23_normal_mode_mapping.png",
        "22-23. Normal Mode half-screen gaze: reproduction and corrected mapping",
        [
            "Before: gaze mapped onto the app's preview only -> every point 'outside', empty heatmap.",
            "After: the extension reports window geometry + zoom; the Short's rectangle is converted to",
            "  logical screen pixels; target = app preview when the app is active, else the browser's Short.",
            "Evidence: tests/integration/test_gaze_normal_mode.py (synthetic geometry; fails on old code),",
            "  tests/browser/...::test_the_page_reports_where_the_short_is_on_the_screen (real Chromium).",
            "Human check by the Director: pending.",
        ],
        "synthetic geometry tests + real-browser fixture",
    )


def media_charts(out: Path) -> None:
    runs = [load(f"media_tls_run{i}.json") for i in (1, 2, 3)]
    runs = [r for r in runs if r]
    if runs:
        fig, ax = plt.subplots(figsize=(9, 4))
        ax.bar(["Brief 012 (fixed 10)"], [8.6])
        for i, r in enumerate(runs, 1):
            ax.bar([f"Brief 013 run {i}"], [r["host"]["receive_fps"]])
        ax.axhline(24, color="#c33", ls="--", lw=1)
        ax.set_ylabel("delivered frames / s (Host -> Guest)")
        ax.set_title("28. Webcam FPS (two processes, loopback, synthetic pictures)")
        save(fig, out, "28_webcam_fps.png", "loopback benchmark; not two computers")
        last = runs[-1]
        card(
            out,
            "27_media_encryption.png",
            "27. Media encryption evidence",
            [
                f"Negotiated (benchmark run 3): Host {last.get('host_cipher')}, Guest {last.get('guest_cipher')}",
                "Certificate fingerprint bound into the HMAC hello (RFC 5929 tls-server-end-point).",
                "Tests: TLS round trip; relay with another certificate refused; plain client refused;",
                "  LAN allowed only with TLS; without cryptography: VPN / this computer only.",
                "One computer only; no external security review.",
            ],
            "loopback benchmark + integration tests",
        )
    player = load("embedded_player.json")
    if player:
        fig, ax = plt.subplots(figsize=(10, 4))
        ids = [f"Short {i + 1}" for i in range(len(player))]
        ax.bar(ids, [p["first_playing_s"] or 0 for p in player], label="load -> playing")
        ax.bar(ids, [p.get("resume_s") or 0 for p in player], label="playVideo -> playing")
        ax.set_ylabel("seconds")
        ax.legend()
        ax.set_title(
            "26. Shared Feed prototype: official embedded player (5 public Shorts, this computer)"
        )
        save(
            fig,
            out,
            "26_embedded_player_prototype.png",
            "real YouTube via the official IFrame player",
        )
    card(
        out,
        "29_local_effects.png",
        "29. Optional local effects",
        [
            "Deferred (Brief 013 M101 rule: P0 motion targets unresolved).",
            "Architecture only: docs/architecture/CUSTOM_EFFECTS.md",
        ],
        "status",
    )


def perf_charts(out: Path) -> None:
    modes = load("modes.json")
    if not modes:
        return
    items = modes if isinstance(modes, list) else list(modes.values())
    names = [m.get("scenario", m.get("name", str(i))) for i, m in enumerate(items)]

    def get(m, *keys):  # type: ignore[no-untyped-def]
        for k in keys:
            m = m.get(k, {}) if isinstance(m, dict) else {}
        return m if isinstance(m, int | float) else 0

    fig, axes = plt.subplots(1, 4, figsize=(18, 4.5))
    axes[0].bar(names, [get(m, "capture_to_recognition_ms", "p95") for m in items])
    axes[0].set_title("capture -> recognition p95 (ms)")
    axes[1].bar(names, [get(m, "cpu_percent_of_machine") for m in items])
    axes[1].set_title("app CPU (% of machine)")
    axes[2].bar(names, [get(m, "ui_lateness_ms", "p99") for m in items])
    axes[2].set_title("UI lateness p99 (ms)")
    axes[3].bar(names, [get(m, "rss_mb") for m in items])
    axes[3].set_title("memory RSS at the end (MB)")
    for ax in axes:
        ax.tick_params(axis="x", labelsize=7, rotation=40)
    fig.suptitle("19 / 30. Combined performance (full app, replayed hand recording)")
    save(fig, out, "19_30_combined_performance.png", "full-app replay benchmark")


def ui_captures(out: Path) -> None:
    # The real Windows platform: the offscreen platform has no fonts (text drawn as boxes).
    from PySide6.QtWidgets import QApplication

    from interactive_scrolling import product
    from interactive_scrolling.config.settings import AppSettings
    from interactive_scrolling.integrations.coop.session import CoopStatus
    from interactive_scrolling.services import offline_services
    from interactive_scrolling.ui.main_window import MainWindow
    from interactive_scrolling.ui.together import TogetherPanel

    app = QApplication.instance() or QApplication([])
    for flag, name in (
        ("1", "25a_gaze_flag_development.png"),
        ("0", "25b_gaze_flag_public_build.png"),
    ):
        os.environ[product.GAZE_ENV] = flag
        product.reset_cache()
        window = MainWindow(
            AppSettings(), camera_factory=None, tracker_factory=None, services=offline_services()
        )
        window.resize(1400, 860)
        window.show()
        window.open_settings("eyes")
        app.processEvents()
        settings = window.settings_window
        settings.resize(1100, 820)
        app.processEvents()
        settings.grab().save(str(out / name))
        INDEX.append(
            (name, f"SYNTHETIC UI (offline services): Eye tracking page, gaze flag {flag}")
        )
        settings.close()
        window.close()
        app.processEvents()
    os.environ.pop(product.GAZE_ENV, None)
    product.reset_cache()
    panel = TogetherPanel()
    panel.resize(420, 420)
    panel.show()
    panel.show_status(CoopStatus(role="host", state="", peer="Friend", approved=True))
    app.processEvents()
    panel.grab().save(str(out / "26b_shared_feed_host_control.png"))
    INDEX.append(("26b_shared_feed_host_control.png", "SYNTHETIC UI: Host's Shared Feed agreement"))
    panel.show_status(
        CoopStatus(role="guest", state="", peer="Host", approved=True, feed_shared=True)
    )
    app.processEvents()
    panel.grab().save(str(out / "26c_shared_feed_guest_watch.png"))
    INDEX.append(
        ("26c_shared_feed_guest_watch.png", "SYNTHETIC UI: Guest's 'Watch the same Short here'")
    )
    panel.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    motion_charts(args.out)
    gaze_charts(args.out)
    media_charts(args.out)
    perf_charts(args.out)
    ui_captures(args.out)
    lines = ["# Brief 013 evidence", "", "| File | Data |", "|---|---|"]
    lines += [f"| `{n}` | {note} |" for n, note in sorted(INDEX)]
    (args.out / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(INDEX)} items written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
