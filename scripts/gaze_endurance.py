"""Automated gaze endurance (Brief 011, CP 76.4): the whole gaze path for a long session.

**Automated, synthetic - not human-use validation.** No webcam and no person: the camera is
the synthetic scene, and the face-landmark model is replaced by ``gaze_simulator.py``, a
simulated face that looks at the calibration dots during calibration and at scripted points
on the Short afterwards. Everything after the face model is the real application: feature
extraction, quality gate, calibration fitting, accuracy check, estimation, filtering, video
mapping, trail, heatmaps, painting, and Doomscroll Together gaze sharing with a real guest
session on this computer (loopback). The real hand and segmentation models also run.

During the run (default 20 minutes) the script exercises:

* calibration at the start and the accuracy check, recalibration halfway;
* gaze views (point, trail, heatmap, point + heatmap, off) every 20 s;
* heatmap views (mine, friend, combined) and heatmap modes (current Short / recent);
* a new Short every 40 s (verified-context reset), theme changes every 60 s;
* the guest sharing gaze at its 10 per second limit, one disconnect and reconnect;
* long accumulation in the recent mode.

Every 5 s it samples memory, CPU, UI lateness, stalls and the sizes of every bounded gaze
structure (trails, heatmap grids, rate windows). The report says whether memory and those
structures stayed bounded.

Usage: python scripts/gaze_endurance.py --minutes 20 --output reports/b11_gaze_endurance.json
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
import argparse
import json
import math
import sys
import threading
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from _tempdir import scratch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import numpy as np  # noqa: E402
import psutil  # noqa: E402
from PySide6.QtCore import QPoint, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from gaze_simulator import Noise, Pose, Setup, Simulator  # noqa: E402
from interactive_scrolling.actions.dispatcher import ActionDispatcher  # noqa: E402
from interactive_scrolling.config.settings import AppSettings, CameraSettings  # noqa: E402
from interactive_scrolling.gestures.engine import GestureEngine  # noqa: E402
from interactive_scrolling.integrations.youtube.controller import YouTubeStatus  # noqa: E402
from interactive_scrolling.integrations.youtube.preview import PreviewFeed  # noqa: E402
from interactive_scrolling.integrations.youtube.protocol import PreviewFrame  # noqa: E402
from interactive_scrolling.services import ControlServices  # noqa: E402
from interactive_scrolling.storage.analytics import AnalyticsStore  # noqa: E402
from interactive_scrolling.storage.settings_store import SettingsStore  # noqa: E402
from interactive_scrolling.ui.theme import apply_theme  # noqa: E402
from synthetic_scene import H, SceneCamera, W  # noqa: E402

VIEWS = ["point", "trail", "heatmap", "point_heatmap", "off"]
HEAT_VIEWS = ["mine", "friend", "combined"]
THEMES = ["black", "white", "gray"]
PATH = [(0.5, 0.3), (0.62, 0.42), (0.35, 0.78), (0.5, 0.55), (0.7, 0.2)]


class Looking:
    """Where the simulated person looks (global logical pixels) and how the head moves."""

    def __init__(self) -> None:
        self.point: tuple[float, float] | None = None
        self.pose = Pose()
        self.lock = threading.Lock()


class SimulatedFace:
    """Stands in for the face-landmark model: a simulated face looking at ``Looking.point``."""

    looking = Looking()
    setup = Setup()

    def __init__(self) -> None:
        self.sim = Simulator(SimulatedFace.setup, noise=Noise(0.3, 0.4, 0.75, seed=21))

    def process(self, image_rgb, timestamp_ms):  # type: ignore[no-untyped-def]
        with self.looking.lock:
            point, pose = self.looking.point, self.looking.pose
        return self.sim.observe(point, pose)

    def close(self) -> None:
        pass


class Controller:
    """A connected browser whose verified preview Short changes on request."""

    def __init__(self) -> None:
        self.short = 1

    def status(self) -> YouTubeStatus:
        return YouTubeStatus(
            listening=True,
            bridge_error=None,
            connections=1,
            browsers=("edge",),
            ready=True,
            reason="",
            target_browser="edge",
            signed_in=True,
            paused=False,
            browser_focused=False,
            preview=True,
            via_preview=True,
            preview_short=f"short{self.short:04d}",
        )


def synthetic_short(number: int) -> bytes:
    """A plain drawn 9:16 picture standing in for a Short (no YouTube content)."""
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QColor, QImage

    image = QImage(360, 640, QImage.Format.Format_RGB888)
    image.fill(QColor.fromHsv((number * 7) % 360, 120, 200))
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(buffer, "JPG", 80)
    return bytes(buffer.data())


def pump(app: QApplication, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.002)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--minutes", type=float, default=20.0)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--min-free-mb", type=float, default=1500.0)
    args = parser.parse_args()
    free_mb = psutil.virtual_memory().available / 2**20
    if free_mb < args.min_free_mb:
        print(f"blocked: only {free_mb:.0f} MB available (need {args.min_free_mb:.0f})")
        return 3

    from interactive_scrolling.core.platform import disable_power_throttling
    from interactive_scrolling.integrations.coop.session import CoopGuest
    from interactive_scrolling.ui.main_window import MainWindow
    from interactive_scrolling.vision.hand_tracker import MediaPipeHandTracker
    from interactive_scrolling.vision.model_assets import SEGMENTER_MODEL, default_model_path
    from interactive_scrolling.vision.segmenter import MediaPipePersonSegmenter

    disable_power_throttling()
    app = QApplication(sys.argv[:1])
    apply_theme(app)
    screen = app.primaryScreen()
    geometry = screen.geometry()
    physical = screen.physicalSize()
    SimulatedFace.setup = Setup(
        screen_w_cm=physical.width() / 10 or 34.5,
        screen_h_cm=physical.height() / 10 or 19.4,
        screen_w_px=geometry.width(),
        screen_h_px=geometry.height(),
    )
    data = scratch("is-gaze-endurance-")
    store = SettingsStore(data / "settings.json")
    user = store.load()
    services = ControlServices(
        engine=GestureEngine(user.gestures),
        dispatcher=ActionDispatcher(None, user.mapping),
        user_settings=user,
        store=store,
        analytics=AnalyticsStore(data / "analytics.sqlite3"),
    )
    settings = AppSettings(camera=CameraSettings(width=W, height=H))
    window = MainWindow(
        settings,
        camera_factory=SceneCamera,
        tracker_factory=lambda: MediaPipeHandTracker(settings.tracking, default_model_path()),
        services=services,
        segmenter_factory=lambda: MediaPipePersonSegmenter(SEGMENTER_MODEL.path()),
        face_factory=SimulatedFace,
    )
    window._data_folder = lambda: data  # type: ignore[method-assign] - never the user's folder
    window.gaze_ui.calibration = None
    controller = Controller()
    services.controller = controller  # type: ignore[assignment]
    feed = PreviewFeed()
    window.preview.feed = feed
    frames = [synthetic_short(i) for i in range(0, 60, 6)]
    feed.attach(lambda: None)
    feed.set_state("streaming", "")
    streaming = threading.Event()
    streaming.set()

    def stream() -> None:
        n = 0
        while streaming.is_set():
            feed.push(PreviewFrame(time.time() * 1000.0, n, frames[n % len(frames)]))
            n += 1
            time.sleep(1 / 30)

    threading.Thread(target=stream, daemon=True).start()
    window.resize(1536, 824)
    window.show()
    window.start_camera()
    gaze = window.gaze_ui
    services.apply_effects(
        replace(
            services.user_settings.effects,
            eye_analytics_enabled=True,
            clown_enabled=True,
            gaze_view="point_heatmap",
            gaze_share=True,
        )
    )
    window.apply_effects(services.user_settings.effects)
    pump(app, 4.0)

    # ---- Doomscroll Together guest on this computer
    window.host_coop("Host", 0, "127.0.0.1")
    host = services._coop_host  # type: ignore[attr-defined]

    def connect_guest() -> CoopGuest:
        guest = CoopGuest("Guest")
        guest.gaze.consent = True
        guest.connect("127.0.0.1", host.port, host.code)
        deadline = time.monotonic() + 10
        while not host.status().pending_approval and time.monotonic() < deadline:
            pump(app, 0.1)
        host.approve()
        deadline = time.monotonic() + 10
        while not guest.gaze.host_share and time.monotonic() < deadline:
            pump(app, 0.1)
        return guest

    guest_box = {"guest": connect_guest()}

    # ---- where the simulated person looks
    looking = SimulatedFace.looking
    started = time.perf_counter()

    def steer() -> None:
        t = time.perf_counter() - started
        target = gaze._target_window
        with looking.lock:
            if target is not None:
                g = target.geometry()
                if target.index < len(target.points):
                    x, y = target.points[target.index]
                    looking.pose = Pose()
                else:  # head sweep: eyes on the centre, head moving
                    x, y = g.width() / 2, g.height() / 2
                    looking.pose = Pose(
                        head_x_cm=5 * math.sin(t * 2.1), yaw_deg=10 * math.sin(t * 1.3 + 1)
                    )
                looking.point = (g.x() + x, g.y() + y)
                return
            u, v = PATH[int(t / 0.9) % len(PATH)]
            r = window.preview.frame_rect()
            origin = window.preview.mapToGlobal(QPoint(0, 0))
            looking.point = (
                origin.x() + r.x() + u * r.width(),
                origin.y() + r.y() + v * r.height(),
            )
            looking.pose = Pose(head_x_cm=1.5 * math.sin(t / 7), yaw_deg=3 * math.sin(t / 11))

    steer_timer = QTimer()
    steer_timer.timeout.connect(steer)
    steer_timer.start(33)

    def guest_send() -> None:
        guest = guest_box["guest"]
        if guest is None:
            return
        t = time.perf_counter() - started
        u, v = PATH[int(t / 1.3 + 2) % len(PATH)]
        guest.send_gaze(u + 0.02 * math.sin(t * 3), v, True)

    guest_timer = QTimer()
    guest_timer.timeout.connect(guest_send)
    guest_timer.start(50)  # faster than allowed: the guest's own 10 per second limit applies

    # ---- UI lateness
    lateness: list[float] = []
    beat_last = [time.perf_counter()]

    def beat() -> None:
        now = time.perf_counter()
        lateness.append(max(0.0, (now - beat_last[0]) * 1000 - 10))
        beat_last[0] = now

    beat_timer = QTimer()
    beat_timer.timeout.connect(beat)
    beat_timer.start(10)

    process = psutil.Process()
    process.cpu_percent(None)
    samples: list[dict] = []
    events: list[dict] = []
    duration = args.minutes * 60
    next_sample = 0.0
    step = {"view": 0, "heat": 0, "theme": 0, "mode": 0}
    done = {"calibrated": False, "checked": False, "recalibrated": False, "reconnected": False}

    def event(name: str, **detail) -> None:  # type: ignore[no-untyped-def]
        events.append({"t": round(time.perf_counter() - started, 1), "event": name, **detail})

    original_stall = window.stall_monitor._on_stall

    def on_stall(stall) -> None:  # type: ignore[no-untyped-def]
        last_action = next((e["event"] for e in reversed(events)), "start")
        event(
            "stall",
            ms=round(stall.duration_ms, 1),
            section=stall.section,
            after=last_action,
            stack=list(stall.ui_stack[-3:]),
        )
        if original_stall is not None:
            original_stall(stall)

    window.stall_monitor._on_stall = on_stall
    checks: list[dict] = []

    def close_dialogs() -> None:
        for widget in app.topLevelWidgets():
            if isinstance(widget, QMessageBox) and widget.isVisible():
                event("dialog closed", text=widget.text()[:120].replace("\n", " | "))
                widget.reject()  # Esc, as a person would
        c = gaze.calibration
        evaluation = c.summary.get("evaluation") if c is not None else None
        if evaluation and (not checks or checks[-1] is not evaluation):
            checks.append(evaluation)
            event("accuracy check finished")

    def effects(**changes) -> None:  # type: ignore[no-untyped-def]
        window.apply_effects(replace(services.user_settings.effects, **changes))

    last = {"view": 0.0, "theme": 0.0, "short": 0.0, "mode": 0.0}
    while True:
        t = time.perf_counter() - started
        if t >= duration:
            break
        pump(app, 0.05)
        close_dialogs()
        busy = gaze._target_window is not None
        if not done["calibrated"] and t > 5 and not busy:
            done["calibrated"] = gaze.calibrate()
            event("calibration started", ok=done["calibrated"])
        elif done["calibrated"] and not done["checked"] and not busy and gaze.calibration:
            done["checked"] = gaze.check_accuracy()
            event("accuracy check started", ok=done["checked"])
        elif not done["recalibrated"] and t > duration / 2 and not busy:
            done["recalibrated"] = gaze.calibrate()
            event("recalibration started", ok=done["recalibrated"])
        if busy:
            continue
        if t - last["view"] >= 20:
            last["view"] = t
            step["view"] += 1
            step["heat"] += 1
            event("view", view=VIEWS[step["view"] % len(VIEWS)])
            effects(
                gaze_view=VIEWS[step["view"] % len(VIEWS)],
                gaze_heatmap_view=HEAT_VIEWS[step["heat"] % len(HEAT_VIEWS)],
            )
        if t - last["theme"] >= 60:
            last["theme"] = t
            step["theme"] += 1
            event("theme", theme=THEMES[step["theme"] % len(THEMES)])
            window.set_theme(THEMES[step["theme"] % len(THEMES)])
        if t - last["short"] >= 40:
            last["short"] = t
            controller.short += 1
            event("new Short")
        if t - last["mode"] >= 150:
            last["mode"] = t
            step["mode"] += 1
            event("heatmap mode", mode=["short", "recent"][step["mode"] % 2])
            effects(gaze_heatmap_mode=["short", "recent"][step["mode"] % 2])
        if not done["reconnected"] and t > duration * 0.6:
            done["reconnected"] = True
            guest_box["guest"].disconnect()
            guest_box["guest"] = None
            pump(app, 2.0)
            event("guest disconnected", remote_track=gaze.layer.remote is not None)
            guest_box["guest"] = connect_guest()
            event("guest reconnected", sharing=guest_box["guest"].gaze.host_share)
        if t >= next_sample:
            next_sample = t + 5
            layer = gaze.layer
            samples.append(
                {
                    "t": round(t, 1),
                    "rss_mb": round(process.memory_info().rss / 2**20, 1),
                    "cpu_percent_machine": round(process.cpu_percent(None) / psutil.cpu_count(), 2),
                    "state": gaze.engine.last.state,
                    "local_trail": len(layer.local.trail),
                    "remote_trail": len(layer.remote.trail) if layer.remote else 0,
                    "heat_shapes": [
                        list(layer.heat_local.grid.shape),
                        list(layer.heat_remote.grid.shape),
                    ],
                    "paint_window": len(layer.paint_ms),
                    "rate_window": len(gaze.rate_window),
                    "host_rate_window": len(host.gaze.times),
                    "observations": gaze.observations,
                    "accepted_remote": host.gaze.accepted,
                    "stalls": window.stall_monitor.stall_count,
                    "max_stall_ms": round(window.stall_monitor.max_stall_ms, 1),
                    "view": services.user_settings.effects.gaze_view,
                }
            )

    report = finish(samples, lateness, events, args, checks, host, gaze)
    steer_timer.stop()
    guest_timer.stop()
    beat_timer.stop()
    if guest_box["guest"] is not None:
        guest_box["guest"].disconnect()
    services.end_coop()
    streaming.clear()
    window.stop_camera()
    window.close()
    pump(app, 1.0)
    text = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in ("samples", "events")}, indent=2))
    return 0 if report["bounded"]["all"] else 1


def finish(samples, lateness, events, args, checks, host, gaze) -> dict:  # type: ignore[no-untyped-def]
    warm = [s for s in samples if s["t"] >= 120] or samples
    rss = np.array([s["rss_mb"] for s in warm])
    ts = np.array([s["t"] for s in warm])
    slope = float(np.polyfit(ts / 60, rss, 1)[0]) if len(warm) >= 3 else None
    quarter = max(1, len(warm) // 4)
    bounded = {
        "trail_max": max(s["local_trail"] for s in samples) <= 120
        and max(s["remote_trail"] for s in samples) <= 120,
        "heat_grid_fixed": all(s["heat_shapes"] == samples[0]["heat_shapes"] for s in samples),
        "paint_window_max": max(s["paint_window"] for s in samples) <= 120,
        "host_rate_window_max": max(s["host_rate_window"] for s in samples) <= 20,
        "rss_growth_under_25mb_per_hour": slope is not None and slope * 60 < 25,
    }
    bounded["all"] = all(bounded.values())
    lat = sorted(lateness)
    return {
        "kind": "gaze-endurance (automated, synthetic face; not human-use validation)",
        "date_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "requested_minutes": args.minutes,
        "measured_seconds": samples[-1]["t"] if samples else 0,
        "rss_mb": {
            "first_quarter_mean": round(float(rss[:quarter].mean()), 1),
            "last_quarter_mean": round(float(rss[-quarter:].mean()), 1),
            "max": round(float(rss.max()), 1),
            "slope_mb_per_minute_after_2_min": round(slope, 3) if slope is not None else None,
        },
        "cpu_percent_of_machine_median": float(
            np.median([s["cpu_percent_machine"] for s in samples[1:]] or [0])
        ),
        "ui_lateness_ms": {
            "p50": round(lat[len(lat) // 2], 2) if lat else None,
            "p99": round(lat[int(0.99 * len(lat))], 2) if lat else None,
            "max": round(lat[-1], 2) if lat else None,
        },
        "stalls": samples[-1]["stalls"] if samples else None,
        "max_stall_ms": samples[-1]["max_stall_ms"] if samples else None,
        "gaze_observations": gaze.observations,
        "remote_positions_accepted": host.gaze.accepted,
        "remote_positions_dropped": dict(host.gaze.dropped),
        "synthetic_accuracy_checks": [
            {k: c.get(k) for k in ("fixation", "video_grid", "tracking_availability", "quality")}
            for c in checks
        ],
        "stall_events": [e for e in events if e["event"] == "stall"],
        "bounded": bounded,
        "events": events,
        "samples": samples,
    }


if __name__ == "__main__":
    raise SystemExit(main())
