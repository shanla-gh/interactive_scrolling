"""Brief 011 screenshots: gaze point, trail, heatmaps, Doomscroll Together gaze, calibration.

**Synthetic demonstration.** There is no person in front of the camera: the gaze positions are
*scripted* (a path of fixations over the Short) and fed into the real drawing path - the same
mapping, layer, heatmap and Doomscroll Together display code the live estimate uses - so the
screenshots show the real widgets, never a real person's gaze. The Short is the drawn
"Synthetic Short" of ``capture_ui_010.py``; the friend's positions come from a real guest
session on this computer (loopback). Calibration and accuracy-check windows are shown
mid-sequence.

Usage: python scripts/capture_gaze_011.py --out screenshots/brief011/final
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
import argparse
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
parser.add_argument("--size", default="1536x824")
ARGS = parser.parse_args()
# capture_ui_010 parses its own arguments at import; give it neutral ones.
_argv = sys.argv
sys.argv = [_argv[0], "--out", str(ARGS.out), "--size", ARGS.size]
import capture_ui_010 as ui  # noqa: E402

sys.argv = _argv

from PySide6.QtCore import QPoint, QPointF  # noqa: E402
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

PATH = [  # scripted fixations (u, v on the Short, seconds)
    (0.5, 0.3, 1.2),
    (0.62, 0.42, 0.8),
    (0.35, 0.78, 1.0),
    (0.5, 0.55, 1.4),
    (0.7, 0.2, 0.6),
    (0.5, 0.32, 1.0),
]
FRIEND = [(0.3, 0.7, 1.0), (0.45, 0.6, 1.2), (0.6, 0.85, 0.8), (0.35, 0.4, 1.0)]


def main() -> int:
    from interactive_scrolling.ui.gaze_calibration import (
        TargetWindow,
        accuracy_points,
        calibration_points,
    )
    from interactive_scrolling.ui.main_window import MainWindow
    from interactive_scrolling.ui.region_selector import RegionSelector

    out = ARGS.out
    out.mkdir(parents=True, exist_ok=True)

    def shot(widget: QWidget, name: str) -> None:
        pixmap = widget.grab()
        path = out / f"{name}.png"
        pixmap.save(str(path))
        print(f"{path}  ({pixmap.width()}x{pixmap.height()})")

    width, height = (int(v) for v in ARGS.size.split("x"))
    app = QApplication.instance() or QApplication(sys.argv[:1])
    apply_theme(app)
    data = scratch("is-gaze-shots-")
    store = SettingsStore(data / "settings.json")
    user = store.load()
    feed = PreviewFeed()
    controller = ui.StubController()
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
    services.controller = controller  # type: ignore[assignment]
    stream = ui.ShortStream(feed)
    stream.start()
    window.start_camera()
    ui.pump(app, 3.0)
    window._update_control_status()
    gaze = window.gaze_ui

    def set_view(view: str, **changes) -> None:  # type: ignore[no-untyped-def]
        effects = replace(services.user_settings.effects, gaze_view=view, **changes)
        window.apply_effects(effects)
        gaze.engine.enabled = False  # scripted positions only; no live estimate in the shots

    def settings_at_bottom() -> None:
        """Show the end of the Eye tracking page (Doomscroll Together sharing)."""
        from PySide6.QtWidgets import QScrollArea

        for area in window.settings_window.findChildren(QScrollArea):
            if area.isVisible():
                bar = area.verticalScrollBar()
                bar.setValue(bar.maximum())
        ui.pump(app, 0.3)

    def to_global(u: float, v: float) -> tuple[float, float]:
        r = window.preview.frame_rect()
        origin = window.preview.mapToGlobal(QPoint(0, 0))
        return origin.x() + r.x() + u * r.width(), origin.y() + r.y() + v * r.height()

    def play(path, seconds_scale: float = 1.0, uncertainty: float | None = 0.12) -> None:  # type: ignore[no-untyped-def]
        gaze.layer.local.uncertainty = uncertainty
        for u, v, dur in path:
            steps = int(dur * seconds_scale * 15)
            for k in range(steps):
                jitter = 0.01 * math.sin(k * 1.7)
                point = to_global(u + jitter, v + jitter * 0.6)
                t = time.perf_counter()
                gaze._show(GazeSample(State.TRACKING, t, point=point, raw_point=point), t)
                app.processEvents()
                time.sleep(1 / 15)

    # ---- the Short with gaze point, trail, heatmap
    set_view("point")
    play(PATH[:3])
    shot(window, "06_gaze_point")
    set_view("trail", gaze_trail_s=2.5)
    play(PATH[3:5])
    shot(window, "07_gaze_trail")
    set_view("heatmap")
    play(PATH, seconds_scale=1.5)
    shot(window, "08_heatmap")
    set_view("point_heatmap")
    play(PATH[:2])
    shot(window, "09_point_and_heatmap")
    set_view("point_heatmap", gaze_heatmap_opacity=0.3)
    ui.pump(app, 0.3)
    shot(window, "10a_heatmap_opacity_30")
    set_view("point_heatmap", gaze_heatmap_opacity=0.85)
    ui.pump(app, 0.3)
    shot(window, "10b_heatmap_opacity_85")
    gaze.reset_heatmap()
    ui.pump(app, 0.3)
    shot(window, "11_heatmap_reset")
    set_view("point")
    t = time.perf_counter()
    outside = to_global(1.35, 0.5)
    gaze._show(GazeSample(State.TRACKING, t, point=outside, raw_point=outside), t)
    ui.pump(app, 0.3)
    shot(window, "12_gaze_outside_video")
    gaze._show(GazeSample(State.UNAVAILABLE, t + 0.1, reason="no face"), t + 0.1)
    ui.pump(app, 0.3)
    shot(window, "13_tracking_unavailable")

    # ---- Eye tracking settings and diagnostics in three themes
    for name in ("black", "white", "gray"):
        window.set_theme(name)
        window.open_settings("eyes")
        ui.pump(app, 0.5)
        shot(window.settings_window, f"14_settings_eye_tracking_{name}")
        settings_at_bottom()
        shot(window.settings_window, f"14_settings_eye_tracking_{name}_lower")
        window.settings_window.close()
    window.set_theme("black")

    # ---- Doomscroll Together: a real guest on this computer shares scripted positions
    from interactive_scrolling.integrations.coop.session import CoopGuest

    window.apply_effects(replace(services.user_settings.effects, gaze_share=True))
    window.host_coop("Alex", 0, "127.0.0.1")
    host = services._coop_host
    guest = CoopGuest("Sam")
    guest.gaze.consent = True
    guest.connect("127.0.0.1", host.port, host.code)
    deadline = time.monotonic() + 5
    while not host.status().pending_approval and time.monotonic() < deadline:
        ui.pump(app, 0.1)
    host.approve()
    deadline = time.monotonic() + 5
    while not guest.gaze.host_share and time.monotonic() < deadline:
        ui.pump(app, 0.1)
    window._update_control_status()
    window.open_settings("eyes")
    ui.pump(app, 0.5)
    settings_at_bottom()
    shot(window.settings_window, "19_gaze_sharing_consent_on")
    window.settings_window.close()
    host.gaze.context_since = 0.0
    set_view("point_heatmap", gaze_heatmap_view="mine")
    friend = iter(FRIEND * 3)
    for u, v, dur in PATH:
        fu, fv, _ = next(friend)
        for k in range(int(dur * 15)):
            point = to_global(u + 0.01 * math.sin(k), v)
            t = time.perf_counter()
            gaze._show(GazeSample(State.TRACKING, t, point=point, raw_point=point), t)
            guest.gaze.last_sent = -1e9
            guest.send_gaze(fu + 0.01 * math.cos(k), fv, True)
            # Diagnostics read the engine's state: mirror the scripted sample there.
            gaze.engine.last = GazeSample(State.TRACKING, t, point=point, raw_point=point)
            gaze.engine.updates += 1
            gaze.engine.valid_updates += 1
            gaze.observations += 1
            gaze.rate_window = [x for x in gaze.rate_window if t - x <= 2.0] + [t]
            ui.pump(app, 1 / 15)
    window._update_control_status()
    ui.pump(app, 0.5)
    shot(window, "16_local_and_friend_markers")
    # The stub face model reports no face; keep it from overriding the scripted state while
    # the diagnostics show the engine as running.
    gaze._on_frame = lambda frame: None  # type: ignore[method-assign]
    gaze.engine.tick = lambda t: gaze.engine.last  # type: ignore[method-assign]
    gaze.engine.enabled = True
    window.console.set_expanded(True)
    tabs = window.console.tabs
    tabs.setCurrentIndex(next(i for i in range(tabs.count()) if tabs.tabText(i) == "Eye tracking"))
    window.console.refresh() if hasattr(window.console, "refresh") else None
    window._refresh_diagnostics() if hasattr(window, "_refresh_diagnostics") else None
    ui.pump(app, 1.2)
    shot(window, "15_diagnostics_eye_tracking")
    window.console.set_expanded(False)
    ui.pump(app, 0.3)
    for view in ("mine", "friend", "combined"):
        set_view("heatmap", gaze_heatmap_view=view)
        ui.pump(app, 0.4)
        shot(window, f"17_heatmap_{view}" if view != "combined" else "18_heatmap_combined")
    host.gaze.secure = False
    window.open_settings("eyes")
    ui.pump(app, 0.5)
    settings_at_bottom()
    shot(window.settings_window, "21_gaze_sharing_not_encrypted")
    window.settings_window.close()
    window.apply_effects(replace(services.user_settings.effects, gaze_share=False))
    window.open_settings("eyes")
    ui.pump(app, 0.5)
    settings_at_bottom()
    shot(window.settings_window, "21b_gaze_sharing_off")
    window.settings_window.close()
    guest.disconnect()
    services.end_coop()

    # ---- guest viewing-region setup, calibration and accuracy check windows
    selector = RegionSelector()
    selector.setGeometry(0, 0, width, height)
    selector.show()
    selector._rect = selector._rect or None
    from PySide6.QtCore import QRectF

    frame = window.preview.frame_rect()
    top_left = window.preview.mapTo(window, QPoint(int(frame.x()), int(frame.y())))
    selector.setGeometry(window.geometry())
    selector._rect = QRectF(QPointF(top_left), frame.size())  # around the Short
    selector.update()
    ui.pump(app, 0.3)
    # The selector is translucent with a clear hole; a widget grab cannot show what is below,
    # and grabbing the screen could capture unrelated windows. Render it over the app window
    # (standing in for the guest's screen-sharing window) instead.
    from PySide6.QtGui import QPainter as _Painter

    canvas = window.grab()  # keeps the display scale: logical coordinates match
    canvas_painter = _Painter(canvas)
    from PySide6.QtGui import QRegion

    selector.render(  # no window background: the selection stays a clear hole
        canvas_painter, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren
    )
    canvas_painter.end()
    path = out / "20_guest_viewing_region_setup.png"
    canvas.save(str(path))
    print(f"{path}  ({canvas.width()}x{canvas.height()})")
    selector.close()
    clock = {"t": 0.0}
    target = TargetWindow(
        lambda: None,
        calibration_points(width, height),
        "Calibration",
        sweep=True,
        clock=lambda: clock["t"],
    )
    target.resize(width, height)
    target.start(full_screen=False)
    target.timer.stop()
    target.index = 3
    clock["t"] = target.started + 0.9
    target.update()
    ui.pump(app, 0.2)
    shot(target, "04a_calibration_dot")
    target.index = len(target.points)
    target.started = clock["t"] - 1.2
    target.update()
    ui.pump(app, 0.2)
    shot(target, "04b_calibration_head_sweep")
    target.close()
    points, _ = accuracy_points(width, height, (width * 0.4, 20.0, width * 0.2, height - 40.0))
    check = TargetWindow(lambda: None, points, "Accuracy check", clock=lambda: clock["t"])
    check.resize(width, height)
    check.start(full_screen=False)
    check.timer.stop()
    check.index = 7
    clock["t"] = check.started + 0.5
    check.update()
    ui.pump(app, 0.2)
    shot(check, "05_accuracy_check")
    check.close()

    stream.stop()
    window.close()
    ui.pump(app, 0.5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
