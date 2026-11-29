"""Brief 012 evidence: research charts and synthetic UI screenshots.

Charts 01-11 are drawn from ``scripts/gaze_research_012.py`` output (aggregate numbers of the
Director's recordings; no images of a person). Screenshot 12 is the accuracy map of the
untouched evaluation session (per-dot means only). Every UI screenshot is a **synthetic
demonstration**: a drawn scene camera, the drawn "Synthetic Short", scripted gaze positions and,
for Doomscroll Studio, an in-process friend on this computer (loopback) whose camera is a
drawn test picture. Nothing here is a two-computer or a real-person result.

Usage: python scripts/capture_012.py --research reports/b12/research_final.json
       --out screenshots/brief012
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
import argparse
import json
import math
import sys
import time
from dataclasses import replace
from pathlib import Path

from _tempdir import scratch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument("--out", type=Path, required=True)
parser.add_argument("--research", type=Path, required=True)
parser.add_argument("--size", default="1536x824")
ARGS = parser.parse_args()
_argv = sys.argv
sys.argv = [_argv[0], "--out", str(ARGS.out), "--size", ARGS.size]
import capture_ui_010 as ui  # noqa: E402

sys.argv = _argv

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from interactive_scrolling.actions.dispatcher import ActionDispatcher  # noqa: E402
from interactive_scrolling.config.settings import AppSettings, CameraSettings  # noqa: E402
from interactive_scrolling.gaze.engine import GazeSample, State  # noqa: E402
from interactive_scrolling.gestures.engine import GestureEngine  # noqa: E402
from interactive_scrolling.integrations.youtube.preview import PreviewFeed  # noqa: E402
from interactive_scrolling.services import ControlServices  # noqa: E402
from interactive_scrolling.storage.analytics import AnalyticsStore  # noqa: E402
from interactive_scrolling.storage.settings_store import SettingsStore  # noqa: E402
from interactive_scrolling.ui.theme import apply_theme  # noqa: E402

B11 = "A0 Brief 011 physical ray"
E2 = "B5 per-axis, inputs chosen per user (Engine 2.0)"
COLOURS = {"Brief 011": "#9aa0a6", "Engine 2.0": "#2a9d8f"}


# ----------------------------------------------------------------------------- charts


def _sessions(rep: dict) -> list[tuple[str, str]]:
    return [(r["session"], r["note"]) for r in rep["recordings"]]


def charts(research: list[dict], out: Path) -> None:
    dev, final = research[0], research[1]
    rows = []  # (label, report, session)
    for rep, tag in ((dev, "dev"), (final, "untouched")):
        for session, note in _sessions(rep):
            rows.append((f"{note}\n({tag})", rep, session))
    labels = [r[0] for r in rows]

    def metric(rep, session, name, seg="evaluation", key="median_px", level="fixation"):  # type: ignore[no-untyped-def]
        return rep["estimators"][name][session][seg][level].get(key)

    def bars(fname: str, title: str, key: str, ylabel: str, seg: str = "evaluation") -> None:
        fig, ax = plt.subplots(figsize=(10, 4.8))
        x = np.arange(len(rows))
        for i, (name, lab) in enumerate(((B11, "Brief 011"), (E2, "Engine 2.0"))):
            vals = [metric(rep, s, name, seg, key) or 0 for _, rep, s in rows]
            b = ax.bar(x + (i - 0.5) * 0.38, vals, 0.38, label=lab, color=COLOURS[lab])
            ax.bar_label(b, fmt="%.2f" if max(vals) <= 1.5 else "%.0f", fontsize=8)
        ax.set_xticks(x, labels, fontsize=8)
        ax.set_ylabel(ylabel)
        ax.set_title(
            title + "\nDirector's recordings; per-dot means after 0.6 s; 12 dots per session"
        )
        ax.legend()
        fig.tight_layout()
        fig.savefig(out / fname, dpi=110)
        plt.close(fig)

    bars("01_baseline_brief011_vs_engine2.png", "Fixation error (screen)", "median_px", "px")
    # 02 inventory as a table
    fig, ax = plt.subplots(figsize=(11, 2.6))
    ax.axis("off")
    inv = dev["recordings"] + final["recordings"]
    table = [
        [
            r["session"][-6:],
            r["note"],
            f"{r['duration_s']} s",
            f"{r['rate_hz']}/s",
            str(r["labelled_targets"]),
            f"{r['screen']['width']}x{r['screen']['height']} @{r['screen']['device_pixel_ratio']}",
            "640x480" if r.get("camera_aspect") in (0.75, None) else str(r.get("camera_aspect")),
            "dev" if r in dev["recordings"] else "untouched",
        ]
        for r in inv
    ]
    ax.table(
        cellText=table,
        colLabels=["id", "note", "length", "rate", "labelled obs.", "screen", "camera", "split"],
        loc="center",
    ).scale(1, 1.6)
    ax.set_title("Recording inventory (recordings/gaze, local, never committed)")
    fig.tight_layout()
    fig.savefig(out / "02_recording_inventory.png", dpi=110)
    plt.close(fig)
    # 03 data quality: quality-gate reasons
    fig, ax = plt.subplots(figsize=(10, 4))
    reasons = sorted({k for r in inv for k in r["reasons"]})
    bottom = np.zeros(len(inv))
    for reason in reasons:
        vals = np.array([r["reasons"].get(reason, 0) / r["observations"] for r in inv])
        ax.bar([r["note"] for r in inv], vals, bottom=bottom, label=reason)
        bottom += vals
    ax.set_ylabel("share of observations")
    ax.set_title("Data quality: quality-gate decisions per recording")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "03_data_quality.png", dpi=110)
    plt.close(fig)
    # 04 all estimators
    fig, ax = plt.subplots(figsize=(11, 5.5))
    names = list(dev["estimators"])
    x = np.arange(len(names))
    for i, (_, rep, s) in enumerate(rows):
        vals = [
            rep["estimators"][n][s]["evaluation"]["fixation"].get("median_px", 0) for n in names
        ]
        ax.barh(x + (i - 1) * 0.27, vals, 0.27, label=labels[i].replace("\n", " "))
    ax.set_yticks(x, names, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel("fixation error, px (lower is better)")
    ax.set_title("Candidate estimators on the real recordings (calibrated on each session's dots)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "04_estimator_comparison.png", dpi=110)
    plt.close(fig)
    bars("05_horizontal_error.png", "Horizontal error (left-right)", "x_median_abs_px", "px")
    bars("06_vertical_error.png", "Vertical error (up-down)", "y_median_abs_px", "px")
    # 07/08 filters
    for fname, key, title in (
        (
            "07_stationary_jitter.png",
            "jitter_rms_px",
            "Jitter of the shown point on held dots (RMS)",
        ),
        (
            "08_transition_latency.png",
            "transition_latency_s",
            "Time until the shown point passes "
            "the middle after the dot jumps (includes the eye's own reaction)",
        ),
    ):
        fig, ax = plt.subplots(figsize=(11, 4.8))
        sessions = [(rep, s) for _, rep, s in rows]
        filters = list(sessions[0][0]["temporal"][sessions[0][1]]["Engine 2.0"])
        x = np.arange(len(filters))
        for i, (rep, s) in enumerate(sessions):
            vals = [rep["temporal"][s]["Engine 2.0"][f].get(key) or 0 for f in filters]
            ax.bar(x + (i - 1) * 0.27, vals, 0.27, label=labels[i].replace("\n", " "))
        ax.set_xticks(x, filters, rotation=30, ha="right", fontsize=7)
        ax.set_title(title + " - 15 observations/s")
        ax.legend(fontsize=7)
        fig.tight_layout()
        fig.savefig(out / fname, dpi=110)
        plt.close(fig)
    # 09 head movement (engine replay)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    segs = ("head_moves_eyes_fixed", "distance_far", "distance_near")
    x = np.arange(len(rows))
    for j, seg in enumerate(segs):
        for i, (lab, suffix) in enumerate(
            (("Brief 011", " (Brief 011 engine)"), ("Engine 2.0", ""))
        ):
            vals = [
                (rep["engine_replay"][s + suffix][seg].get("shown_median_error_px") or 0)
                for _, rep, s in rows
            ]
            ax.bar(x * 3 + j + (i - 0.5) * 0.4, vals, 0.4, color=COLOURS[lab],
                   alpha=0.5 + 0.25 * j, label=f"{lab} {seg}" if True else None)  # fmt: skip
    ax.set_xticks(x * 3 + 1, labels, fontsize=8)
    ax.set_ylabel("error of the shown point, px")
    ax.set_title("Head movement and distance passes (live engine replay; centre dot)")
    ax.legend(fontsize=6, ncol=2)
    fig.tight_layout()
    fig.savefig(out / "09_head_movement.png", dpi=110)
    plt.close(fig)
    # 10 calibration strategies
    fig, ax = plt.subplots(figsize=(10, 4.5))
    strategies = list(next(iter(dev["calibration_strategies"].values())))
    x = np.arange(len(strategies))
    for i, (_, rep, s) in enumerate(rows):
        vals = [rep["calibration_strategies"][s][k]["fixation_median_px"] for k in strategies]
        ax.bar(x + (i - 1) * 0.27, vals, 0.27, label=labels[i].replace("\n", " "))
    ax.set_xticks(x, strategies, fontsize=8, rotation=15)
    ax.set_ylabel("error on the 8 dots no strategy uses, px")
    ax.set_title("Calibration strategies re-using the recorded dots (proxy; inconclusive)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(out / "10_calibration_comparison.png", dpi=110)
    plt.close(fig)
    # 11 independent evaluation table
    s = final["recordings"][0]["session"]
    fig, ax = plt.subplots(figsize=(10, 2.8))
    ax.axis("off")
    keys = [
        ("median_px", "fixation error px"),
        ("x_median_abs_px", "horizontal px"),
        ("y_median_abs_px", "vertical px"),
        ("vertical_thirds", "right vertical third"),
        ("region_3x3", "right ninth"),
        ("short_relative_median", "error / Short size"),
    ]
    cells = [
        [label]
        + [str(final["estimators"][n][s]["evaluation"]["fixation"].get(k)) for n in (B11, E2)]
        for k, label in keys
    ]
    ax.table(cellText=cells, colLabels=["untouched session (12 dots)", "Brief 011", "Engine 2.0"],
             loc="center").scale(1, 1.5)  # fmt: skip
    ax.set_title("Independent evaluation: the untouched recording, evaluated once")
    fig.tight_layout()
    fig.savefig(out / "11_independent_evaluation.png", dpi=110)
    plt.close(fig)


# ----------------------------------------------------------------------------- UI


def main() -> int:
    out = ARGS.out
    out.mkdir(parents=True, exist_ok=True)
    research = json.loads(ARGS.research.read_text(encoding="utf-8"))
    charts(research, out)
    print("charts written")

    from interactive_scrolling.ui.gaze_accuracy_map import AccuracyMapDialog
    from interactive_scrolling.ui.main_window import MainWindow

    def shot(widget: QWidget, name: str) -> None:
        pixmap = widget.grab()
        path = out / f"{name}.png"
        pixmap.save(str(path))
        print(f"{path}  ({pixmap.width()}x{pixmap.height()})")

    width, height = (int(v) for v in ARGS.size.split("x"))
    app = QApplication.instance() or QApplication(sys.argv[:1])
    apply_theme(app)

    # ---- 12 accuracy map of the untouched session (Engine 2.0, per-dot means)
    import gaze_research_012 as research_mod
    from interactive_scrolling.gaze.axis_model import AxisModel

    final_path = next(
        p for p in (ROOT / "recordings" / "gaze").glob("*.json")
        if research[1]["recordings"][0]["session"] in p.name
    )  # fmt: skip
    rec = research_mod.load(final_path)
    model = AxisModel(sweep_group=research_mod.SWEEP)
    model.fit(*research_mod.calibration_set(rec))
    rows = [o for o in rec.seg("evaluation", "corners") if o.since >= 0.6 and o.valid]
    pred = model.predict_many([o.features for o in rows], checked=False)
    from interactive_scrolling.ui.gaze_accuracy_map import point_results

    points = point_results([o.target for o in rows], [tuple(p) for p in pred.tolist()], set())
    ev = research[1]["estimators"][E2][rec.session]["evaluation"]["fixation"]
    evaluation = {
        "fixation": {
            "median_px": ev["median_px"],
            "x_median_abs_px": ev["x_median_abs_px"],
            "y_median_abs_px": ev["y_median_abs_px"],
            "x_bias_px": ev["x_bias_px"],
            "y_bias_px": ev["y_bias_px"],
            "vertical_thirds_accuracy": ev["vertical_thirds"],
            "region_3x3_accuracy": ev["region_3x3"],
        },
        "tracking_availability": 1.0,
        "jitter_px": "see chart 07",
    }
    dialog = AccuracyMapDialog(points, evaluation, rec.size, None)
    dialog.resize(820, 620)
    dialog.show()
    ui.pump(app, 0.4)
    shot(dialog, "12_target_vs_predicted_untouched_session")
    dialog.close()

    # ---- the window with the synthetic scene and Short
    data = scratch("is-b12-shots-")
    store = SettingsStore(data / "settings.json")
    user = store.load()
    feed = PreviewFeed()
    services = ControlServices(
        engine=GestureEngine(user.gestures),
        dispatcher=ActionDispatcher(None, user.mapping),
        user_settings=user,
        store=store,
        analytics=AnalyticsStore(data / "analytics.sqlite3"),
    )
    window = MainWindow(
        AppSettings(camera=CameraSettings(width=ui.W, height=ui.H)),
        camera_factory=ui.SceneCamera,
        tracker_factory=ui.ScriptedHand,
        services=services,
        segmenter_factory=ui.OutlineSegmenter,
        face_factory=ui.StubFace,
    )
    window.preview.feed = feed
    window.resize(width, height)
    window.move(0, 0)
    window.show()
    services.controller = ui.StubController()  # type: ignore[assignment]
    stream = ui.ShortStream(feed)
    stream.start()
    window.start_camera()
    ui.pump(app, 3.0)
    window._update_control_status()
    gaze = window.gaze_ui

    def set_view(view: str, **changes) -> None:  # type: ignore[no-untyped-def]
        window.apply_effects(replace(services.user_settings.effects, gaze_view=view, **changes))
        gaze.engine.enabled = False

    def to_global(u: float, v: float) -> tuple[float, float]:
        r = window.preview.frame_rect()
        origin = window.preview.mapToGlobal(QPoint(0, 0))
        return origin.x() + r.x() + u * r.width(), origin.y() + r.y() + v * r.height()

    path = [(0.5, 0.3, 1.0), (0.62, 0.45, 0.8), (0.35, 0.78, 1.0), (0.5, 0.55, 1.2)]

    def play(seq, uncertainty: float = 0.25) -> None:  # type: ignore[no-untyped-def]
        # Uncertainty from the measured real error (about a quarter of the Short).
        gaze.layer.local.uncertainty = uncertainty
        for u, v, dur in seq:
            for k in range(int(dur * 15)):
                point = to_global(u + 0.01 * math.sin(k * 1.7), v)
                t = time.perf_counter()
                gaze._show(GazeSample(State.TRACKING, t, point=point, raw_point=point), t)
                app.processEvents()
                time.sleep(1 / 15)

    set_view("point")
    play(path[:2])
    shot(window, "13_gaze_point_over_the_video_viewport")
    set_view("trail", gaze_trail_s=2.0)
    play(path[1:3])
    shot(window, "14_trajectory")
    set_view("point_heatmap")
    play(path * 2)
    shot(window, "15_heatmap")

    # ---- 16 open palm: pause then resume (stub browser), control-bar feedback
    from interactive_scrolling.actions.types import ControlMode
    from interactive_scrolling.gestures.types import GestureEvent, GestureType
    from interactive_scrolling.vision.landmarks import Handedness

    window.set_control_mode(ControlMode.LIVE_CONTROL)
    for i in range(2):
        services.dispatcher.submit(
            GestureEvent(GestureType.STOP_GESTURE, time.perf_counter_ns(), 1, Handedness.RIGHT)
        )
        ui.pump(app, 2.3)
        shot(window.control_bar, f"16_open_palm_toggle_{'1_pause' if i == 0 else '2_resume'}")
    window.set_control_mode(ControlMode.TRACKING_ONLY)

    # ---- 24-26 sliding theme toggle, 27 settings
    for n, name in (("24", "black"), ("25", "gray"), ("26", "white")):
        window.set_theme(name)
        ui.pump(app, 0.4)
        shot(window._top_bar, f"{n}_theme_toggle_{name}")
    window.set_theme("gray")
    window.open_settings("appearance")
    ui.pump(app, 0.5)
    shot(window.settings_window, "27_unified_settings_appearance")
    window.open_settings("eyes")
    ui.pump(app, 0.5)
    shot(window.settings_window, "27b_unified_settings_eye_tracking")
    window.settings_window.close()
    window.set_theme("black")

    # ---- Doomscroll Studio with an in-process friend (loopback, synthetic camera)
    from interactive_scrolling.integrations.coop.session import CoopGuest
    from interactive_scrolling.integrations.studio.media import ShareMode
    from interactive_scrolling.integrations.studio.session import StudioMedia

    window.apply_effects(replace(services.user_settings.effects, gaze_share=True))
    window.host_coop("Alex", 0, "127.0.0.1")
    host = services._coop_host  # type: ignore[attr-defined]
    guest = CoopGuest("Sam")
    guest.gaze.consent = True
    guest.connect("127.0.0.1", host.port, host.code)
    deadline = time.monotonic() + 5
    while not host.status().pending_approval and time.monotonic() < deadline:
        ui.pump(app, 0.1)
    host.approve()
    while not guest.approved and time.monotonic() < deadline:
        ui.pump(app, 0.1)
    window._update_control_status()
    window.open_studio()
    ws = window.studio.workspace
    ui.pump(app, 0.8)
    shot(window, "21_remote_camera_unavailable_or_not_shared")
    friend = StudioMedia()
    friend.set_mode(ShareMode.CAMERA)
    import cv2

    picture = np.zeros((360, 640, 3), dtype=np.uint8)
    picture[...] = (40, 60, 90)
    cv2.circle(picture, (320, 170), 80, (200, 170, 150), -1)
    cv2.putText(picture, "SYNTHETIC FRIEND CAMERA", (110, 330), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                (255, 255, 255), 2, cv2.LINE_AA)  # fmt: skip
    ws.share_box.setChecked(True)
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        friend.reconcile(None, guest)
        if friend.peer is not None:
            friend.peer._last_offer = -1e9
            friend.peer.offer(picture)
        ui.pump(app, 0.12)
        if ws.remote_view.state == "connected":
            break
    host.gaze.context_since = 0.0
    set_view("point_heatmap", gaze_heatmap_view="combined")
    for u, v, dur in path:
        for k in range(int(dur * 15)):
            point = to_global(u + 0.01 * math.sin(k), v)
            t = time.perf_counter()
            gaze._show(GazeSample(State.TRACKING, t, point=point, raw_point=point), t)
            guest.gaze.last_sent = -1e9
            guest.send_gaze(0.4 + 0.1 * math.cos(k / 5), 0.6, True)
            friend.reconcile(None, guest)
            if friend.peer is not None:
                friend.peer._last_offer = -1e9
                friend.peer.offer(picture)
            ui.pump(app, 1 / 15)
    shot(window, "17_doomscroll_studio_full_layout")
    shot(ws.you, "18a_participant_panel_you")
    shot(ws.friend, "18b_participant_panel_friend")
    shot(window, "20_webcam_sharing_state")
    shot(window, "23_multiplayer_gaze")
    shot(ws.centre, "22_shared_feed_status_host")
    ws.you.set_collapsed(True)
    ws.friend.set_collapsed(True)
    ui.pump(app, 0.5)
    shot(window, "19_collapsed_participant_panels")
    ws.you.set_collapsed(False)
    ws.friend.set_collapsed(False)
    window.console.set_expanded(True)
    ui.pump(app, 1.0)
    shot(window, "28_combined_performance_diagnostics")
    window.console.set_expanded(False)
    for name in ("gray", "white"):
        window.set_theme(name)
        ui.pump(app, 0.6)
        shot(window, f"17b_doomscroll_studio_{name}")
    window.set_theme("black")
    # The guest side of the centre text (what a friend sees there).
    from interactive_scrolling.ui.studio_controller import SHORT_GUEST

    ws.short_label.setText(SHORT_GUEST)
    ws.short_label.repaint()
    shot(ws.short_label, "22b_shared_feed_status_guest_text")
    friend.stop("done")
    window.studio.close()
    guest.disconnect()
    services.end_coop()
    ui.finish(app, window, stream)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
