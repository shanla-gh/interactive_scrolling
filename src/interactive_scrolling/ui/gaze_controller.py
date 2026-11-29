"""Passive gaze in the application window (Brief 011): engine, calibration, video mapping,
heatmaps, Doomscroll Together sharing and diagnostics, owned by one object.

Data flow (UI thread, at the face worker's rate, at most 15 per second):

    face result -> GazeEngine (features, calibrated screen point, filter)
               -> mapping.to_video (the Short's actual rectangle in the preview)
               -> GazeLayer (marker, trail) and Heatmap (current Short / recent viewing)
               -> optional: a normalized position for the friend (Doomscroll Together)

Nothing here can execute an action: the results are drawn, and the shared position is a
display message the receiving side only draws.
"""

from __future__ import annotations

import json
import logging
import math
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from PySide6.QtCore import QObject, QPoint, Qt
from PySide6.QtWidgets import QApplication, QMessageBox

from interactive_scrolling.gaze import calibration as cal
from interactive_scrolling.gaze import calibration_store as store
from interactive_scrolling.gaze.axis_model import AxisModel
from interactive_scrolling.gaze.engine import POSITION_CHANGED, GazeEngine, State
from interactive_scrolling.gaze.features import extract
from interactive_scrolling.gaze.mapping import browser_video_rect, to_video
from interactive_scrolling.product import gaze_available
from interactive_scrolling.ui.gaze_accuracy_map import AccuracyMapDialog, point_results
from interactive_scrolling.ui.gaze_calibration import (
    TargetWindow,
    accuracy_points,
    calibration_points,
)
from interactive_scrolling.ui.gaze_layer import GazeLayer, Track
from interactive_scrolling.vision.compositing import MaskCompositor

if TYPE_CHECKING:
    from interactive_scrolling.ui.main_window import MainWindow

log = logging.getLogger(__name__)

STATUS_TEXT = {
    State.CALIBRATION_REQUIRED: "Gaze: calibrate first (Settings, Eye tracking)",
    State.LOW_QUALITY: "Gaze: low tracking quality",
    State.UNAVAILABLE: "Gaze: no face in view",
}


def screen_info(screen) -> store.ScreenInfo:  # type: ignore[no-untyped-def]
    g = screen.geometry()
    size = screen.physicalSize()
    return store.ScreenInfo(
        name=screen.name(),
        x=g.x(),
        y=g.y(),
        width=g.width(),
        height=g.height(),
        device_pixel_ratio=round(float(screen.devicePixelRatio()), 3),
        physical_width_mm=round(float(size.width()), 1),
        physical_height_mm=round(float(size.height()), 1),
    )


class GazeController(QObject):
    def __init__(self, window: MainWindow) -> None:
        super().__init__(window)
        self.window = window
        self.engine = GazeEngine()
        self.layer = GazeLayer()
        window.preview.gaze_layer = self.layer
        self.calibration: store.Calibration | None = (
            store.load(self.data_folder) if gaze_available() else None
        )
        self.last_check: tuple | None = None
        """(point results, screen size, video rectangle) of the last accuracy check; memory only."""
        self.calibration_issue = ""
        self._last_face_ts: int | None = None
        self._busy = False
        self._target_window: TargetWindow | None = None
        self.context: str | None = None
        self.video_point = None
        self.observations = 0
        self.rate_window: list[float] = []
        self.sent = 0
        self.viewing_region: tuple[float, float, float, float] | None = None
        self.browser_video: tuple | None = None
        """Brief 013: (video rectangle in CSS px, window geometry) of the browser's Short."""
        self.counters: Counter[str] = Counter()
        """Brief 013 (CP 99.2): which layer a gaze observation got to, for Diagnostics."""
        self.target = "none"
        """Guest: where the shared Short is on this screen (global logical pixels)."""
        self.apply_settings()

    # ------------------------------------------------------------------ settings

    @property
    def data_folder(self) -> Path:
        return self.window._data_folder()

    @property
    def effects(self):  # type: ignore[no-untyped-def]
        return self.window.services.user_settings.effects

    @property
    def wanted(self) -> bool:
        """The face worker and the engine are needed (otherwise nothing runs)."""
        if not gaze_available():
            return False  # Brief 013: a build without gaze runs none of it
        e = self.effects
        return e.gaze_view != "off" or e.gaze_share or self._busy

    def apply_settings(self) -> None:
        e = self.effects
        layer = self.layer
        layer.view = e.gaze_view if gaze_available() else "off"
        layer.opacity = e.gaze_heatmap_opacity
        layer.trail_s = e.gaze_trail_s
        layer.heatmap_view = e.gaze_heatmap_view
        layer.show_friend = e.gaze_show_friend
        if layer.heat_local.mode != e.gaze_heatmap_mode:
            layer.heat_local.mode = e.gaze_heatmap_mode
            layer.heat_remote.mode = e.gaze_heatmap_mode
            self.reset_heatmap()
        self.engine.enabled = self.wanted
        self._apply_calibration()
        if not self.engine.enabled:
            self.engine.reset()
            self.layer.local.clear()
        self.window.preview.update()

    def _apply_calibration(self) -> None:
        calibration = self.calibration
        if calibration is None:
            self.engine.set_calibration(None)
            self.calibration_issue = ""
            self._set_uncertainty(None)
            return
        app = QApplication.instance()
        screens = [screen_info(s) for s in app.screens()] if app is not None else []
        valid, reason = calibration.validity(screens, self._camera_info())
        self.calibration_issue = reason
        self.engine.set_calibration(calibration if valid else None)
        evaluation = calibration.summary.get("evaluation", {})
        self._set_uncertainty(evaluation.get("video_relative_median"))

    def _set_uncertainty(self, video_relative: float | None) -> None:
        self.layer.heat_local.set_uncertainty(video_relative)
        self.layer.local.uncertainty = video_relative

    def _camera_info(self) -> store.CameraInfo | None:
        frame = self.window.video.frame
        if frame is None:
            return None
        h, w = frame.image_rgb.shape[:2]
        return store.CameraInfo(int(self.window.camera_combo.currentData()), w, h)

    # ------------------------------------------------------------------ live update

    failed: str = ""
    """Set when the gaze path raised: gaze is switched off for the session, nothing else is."""

    def on_frame(self, frame) -> None:  # type: ignore[no-untyped-def]
        """Called for every displayed camera frame. Any error stays here: gaze switches off,
        the camera, hand control and the preview are unaffected (CP 77.5)."""
        if self.failed:
            return
        try:
            self._on_frame(frame)
        except Exception as exc:
            self.fail(exc)

    def fail(self, exc: BaseException) -> None:
        self.failed = f"{type(exc).__name__}: {exc}"
        log.exception("Passive gaze stopped after an error; hand control is unaffected.")
        self.engine.enabled = False
        self.layer.view = "off"
        self.layer.local.clear()
        self.window.preview.update()

    def _on_frame(self, frame) -> None:  # type: ignore[no-untyped-def]
        worker = self.window.face_worker
        if not self.engine.enabled or worker is None:
            return
        result = worker.latest()
        if result is None or result.timestamp_ns == self._last_face_ts:
            return
        if not MaskCompositor.usable(
            result.timestamp_ns, result.session, frame.capture_ns, frame.session
        ):
            return
        self._last_face_ts = result.timestamp_ns
        self.counters["face results"] += 1
        h, w = frame.image_rgb.shape[:2]
        t = result.timestamp_ns / 1e9
        sample = self.engine.update(t, result.value, h / w)
        self.observations += 1
        self.rate_window = [x for x in self.rate_window if t - x <= 2.0] + [t]
        self._show(sample, t)

    def _show(self, sample, t: float) -> None:  # type: ignore[no-untyped-def]
        layer = self.layer
        preview = self.window.preview
        layer.status = STATUS_TEXT.get(sample.state, "")
        if self.calibration_issue and sample.state == State.CALIBRATION_REQUIRED:
            layer.status = "Gaze: recalibrate (" + self.calibration_issue + ")"
        point = None
        self.counters[f"state {sample.state}"] += 1
        target = self._target()
        self.target = target[0]
        if sample.state == State.TRACKING and sample.point is not None:
            self.counters[f"mapped to {target[0]}"] += 1
            if target[0] != "none":
                point = to_video(sample.point, target[1], target[2])
        self.video_point = point
        if point is None:
            layer.local.add(t, None, None, False)
        else:
            layer.local.add(t, point.u, point.v, point.inside)
            self.counters["inside the Short" if point.inside else "outside the Short"] += 1
            if not point.inside:
                layer.status = "Gaze: outside the video"
            elif target[0] == "browser":
                layer.status = "Gaze: on the Short in the browser"
        showing = target[0] == "browser" or (
            preview.image is not None and preview.status is not None
        )
        if showing and point is not None and point.inside:
            layer.heat_local.add(t, point.u, point.v)
        else:
            layer.heat_local.add(t, None, None)
        self._share(sample)
        if layer.active:
            preview.update()

    def _target(self) -> tuple[str, tuple[float, float], tuple[float, float, float, float]]:
        """Where the Short the user watches is (Brief 013, M99): the app's own preview while the
        app is the active window and shows the Short; otherwise the Short in the browser tab
        (its screen position reported by the extension); otherwise the preview if it shows the
        Short; else nowhere. (kind, origin added to the rectangle, rectangle)."""
        preview = self.window.preview
        preview_shows = (
            preview.isVisible() and self.window.isVisible() and preview.image is not None
        )
        app_front = self.window.isActiveWindow()
        if preview_shows and (app_front or self.browser_video is None):
            origin = preview.mapToGlobal(QPoint(0, 0))
            r = preview.frame_rect()
            return "preview", (origin.x(), origin.y()), (r.x(), r.y(), r.width(), r.height())
        if self.browser_video is not None:
            rect, window = self.browser_video
            app = QApplication.instance()
            screen = app.primaryScreen() if app is not None else None
            if app is not None:
                found = app.screenAt(QPoint(int(window[0] + window[2] / 2), int(window[1] + 40)))
                screen = found or screen
            dpr = screen.devicePixelRatio() if screen is not None else 1.0
            return "browser", (0.0, 0.0), browser_video_rect(rect, window, dpr)
        return "none", (0.0, 0.0), (0.0, 0.0, 0.0, 0.0)

    def _share(self, sample) -> None:  # type: ignore[no-untyped-def]
        """Guest in Doomscroll Together: the position relative to the marked shared Short."""
        services = self.window.services
        if (
            not gaze_available()
            or not self.effects.gaze_share
            or services.coop_status().role != "guest"
        ):
            return
        region = self.viewing_region
        if region is None:
            return  # no valid mapping: nothing is sent
        if sample.state == State.TRACKING and sample.point is not None:
            vp = to_video(sample.point, (0.0, 0.0), region)
            if vp is not None:
                self.sent += services.share_gaze(vp.u, vp.v, vp.inside)
                return
        self.sent += services.share_gaze(None, None, False)

    def set_viewing_region(self, region: tuple[float, float, float, float] | None) -> None:
        self.viewing_region = region

    def on_status(self, status) -> None:  # type: ignore[no-untyped-def]
        """Browser status (twice a second): the verified Short identity for the heatmap."""
        context = getattr(status, "preview_short", None) if status is not None else None
        # Brief 013: the Short watched in the browser counts too (no live preview needed).
        if context is None and status is not None:
            context = getattr(status, "browser_short", None)
        self.browser_video = getattr(status, "browser_video", None) if status is not None else None
        if context != self.context:
            self.context = context
            self.window.services.set_gaze_context(context)
            self.layer.heat_local.set_context(context)
            # Brief 012: a trail never continues onto another Short (in either heatmap mode).
            self.layer.local.clear()
            self.layer.heat_remote.set_context(context)
            if self.layer.remote is not None:
                self.layer.remote.clear()
        now = time.perf_counter()
        if self.engine.enabled:
            before = self.engine.last.state
            sample = self.engine.tick(now)
            if sample.state != before:
                self._show(sample, sample.t)
        self.remote_tick(now)

    def reset_heatmap(self) -> None:
        self.layer.heat_local.reset(self.context)
        self.layer.heat_remote.reset(self.context)
        self.window.preview.update()

    # ------------------------------------------------------------------ remote (Together)

    def remote(self, name: str, u: float | None, v: float | None, inside: bool, t: float) -> None:
        """A friend's shared position (already validated by the session)."""
        if self.layer.remote is None or self.layer.remote.name != name:
            from interactive_scrolling.ui.gaze_layer import REMOTE_COLOUR

            self.layer.remote = Track(name, REMOTE_COLOUR)
        now = time.perf_counter()
        self.layer.remote.add(now, u, v, inside)
        if u is not None and v is not None and inside:
            self.layer.heat_remote.add(now, u, v)
        else:
            self.layer.heat_remote.add(now, None, None)
        self.window.preview.update()

    def remote_tick(self, now: float) -> None:
        track = self.layer.remote
        if track is not None and now - track.t > 1.0 and track.point is not None:
            track.add(now, None, None, False)  # stale: hide, never extrapolate
            self.window.preview.update()

    def clear_remote(self) -> None:
        self.layer.remote = None
        self.layer.heat_remote.reset(self.context)
        self.window.preview.update()

    # ------------------------------------------------------------------ calibration

    def _source(self):  # type: ignore[no-untyped-def]
        worker = self.window.face_worker
        frame = self.window.video.frame
        aspect = (
            frame.image_rgb.shape[0] / frame.image_rgb.shape[1] if frame is not None else 9 / 16
        )

        def latest():  # type: ignore[no-untyped-def]
            result = worker.latest() if worker is not None else None
            if result is None:
                return None
            return result.timestamp_ns, extract(result.value, aspect)

        return latest

    def _ready(self) -> bool:
        from interactive_scrolling.core.pipeline import CameraState

        if self.window.face_worker is None:
            self.window.show_notice("Face landmarks are not available in this build.")
            return False
        if self.window._camera_state is not CameraState.RUNNING:
            self.window.show_notice("Start the camera first; the calibration uses it.")
            return False
        return self._target_window is None

    def calibrate(self) -> bool:
        if not gaze_available() or not self._ready():
            return False
        self._busy = True
        self.window._update_face_worker()
        screen = self.window.screen()
        info = screen_info(screen)
        points = calibration_points(info.width, info.height)
        window = TargetWindow(
            self._source(), points, "Calibration", sweep=True, sweep_group=len(points)
        )
        window.setGeometry(screen.geometry())
        window.finished.connect(lambda samples: self._calibrated(samples, info))
        self._target_window = window
        window.start()
        return True

    def _calibrated(self, samples, info: store.ScreenInfo) -> None:  # type: ignore[no-untyped-def]
        self._target_window = None
        self._busy = False
        self.window._update_face_worker()
        if samples is None:
            log.info("Gaze calibration cancelled.")
            return
        try:
            calibration, summary = fit_calibration(samples, info, self._camera_info())
        except ValueError as exc:
            self._message("Calibration not possible", f"{exc}. Check the lighting and try again.")
            return
        self.calibration = calibration
        store.save(self.data_folder, calibration)
        self.apply_settings()
        log.info("Gaze calibrated: %s", summary)
        self._result_dialog(calibration)

    def check_accuracy(self) -> bool:
        if not gaze_available():
            return False
        if self.calibration is None:
            self.window.show_notice("Calibrate first (Settings, Eye tracking).")
            return False
        if not self._ready():
            return False
        self._busy = True
        self.window._update_face_worker()
        screen = self.window.screen()
        info = screen_info(screen)
        video_rect = self._video_rect_on(screen)
        points, grid = accuracy_points(info.width, info.height, video_rect)
        window = TargetWindow(self._source(), points, "Accuracy check", lead_in_s=1.0)
        window.setGeometry(screen.geometry())
        window.finished.connect(lambda samples: self._checked(samples, info, grid, video_rect))
        self._target_window = window
        window.start()
        return True

    def _video_rect_on(self, screen) -> tuple[float, float, float, float] | None:  # type: ignore[no-untyped-def]
        preview = self.window.preview
        if not preview.isVisible() or not self.window.isVisible():
            return None
        r = preview.frame_rect()
        origin = preview.mapToGlobal(QPoint(int(r.x()), int(r.y())))
        g = screen.geometry()
        return (origin.x() - g.x(), origin.y() - g.y(), r.width(), r.height())

    def _checked(self, samples, info, grid, video_rect) -> None:  # type: ignore[no-untyped-def]
        self._target_window = None
        self._busy = False
        self.window._update_face_worker()
        if samples is None or self.calibration is None:
            return
        evaluation = evaluate(self.calibration, samples, info, grid, video_rect)
        # Per-point results are shown in the accuracy map and kept in memory only.
        self.last_check = (evaluation.pop("points", []), (info.width, info.height), video_rect)
        previous = self.calibration.summary.get("evaluation", {}).get("fixation", {})
        current = evaluation.get("fixation", {})
        if previous.get("x_bias_px") is not None and current.get("x_bias_px") is not None:
            evaluation["drift_px"] = round(
                math.dist(
                    (previous["x_bias_px"], previous["y_bias_px"]),
                    (current["x_bias_px"], current["y_bias_px"]),
                ),
                1,
            )
        self.calibration.summary["evaluation"] = evaluation
        self.calibration.summary["evaluated"] = datetime.now().isoformat(timespec="minutes")
        store.save(self.data_folder, self.calibration)
        self.apply_settings()
        log.info("Gaze accuracy check: %s", json.dumps(evaluation))
        self._result_dialog(self.calibration)

    def delete_calibration(self) -> None:
        store.delete(self.data_folder)
        self.calibration = None
        self.apply_settings()

    def _message(self, title: str, text: str) -> None:
        box = QMessageBox(self.window)
        box.setWindowTitle(title)
        box.setText(text)
        box.open()

    def _result_dialog(self, calibration: store.Calibration) -> None:
        box = QMessageBox(self.window)
        box.setWindowTitle("Gaze calibration")
        box.setText(describe(calibration))
        check = box.addButton("Run accuracy check", QMessageBox.ButtonRole.ActionRole)
        again = box.addButton("Recalibrate", QMessageBox.ButtonRole.ActionRole)
        show_map = None
        if self.last_check is not None and calibration.summary.get("evaluation"):
            show_map = box.addButton("Show accuracy map", QMessageBox.ButtonRole.ActionRole)
        done = box.addButton("Done", QMessageBox.ButtonRole.AcceptRole)
        box.setEscapeButton(done)  # Esc and the window's close button work

        def clicked(b) -> None:  # type: ignore[no-untyped-def]
            if b is check:
                self.check_accuracy()
            elif b is again:
                self.calibrate()
            elif show_map is not None and b is show_map:
                self.show_accuracy_map()

        box.buttonClicked.connect(clicked)
        box.open()

    def show_accuracy_map(self) -> AccuracyMapDialog | None:
        if self.last_check is None or self.calibration is None:
            return None
        points, screen, video_rect = self.last_check
        dialog = AccuracyMapDialog(
            points, self.calibration.summary.get("evaluation", {}), screen, video_rect, self.window
        )
        dialog.open()
        self._map_dialog = dialog
        return dialog
        self.window.settings_window.refresh()

    # ------------------------------------------------------------------ diagnostics

    def diagnostics(self) -> str:
        e = self.engine
        rate = len(self.rate_window) / 2.0 if self.rate_window else 0.0
        c = self.calibration
        lines = [
            (f"Screen gaze     STOPPED after an error: {self.failed}\n" if self.failed else "")
            + (
                f"Gaze overlay    STOPPED after a drawing error: {self.window.preview.gaze_error}\n"
                if self.window.preview.gaze_error
                else ""
            )
            + f"Gaze mapping    {self.target}; "
            + ", ".join(f"{k} {v}" for k, v in sorted(self.counters.items()))
            + "\n"
            + f"Screen gaze     {'on' if e.enabled else 'off'}; state {e.last.state}"
            + (f" ({e.last.reason})" if e.last.reason else "")
            + (f"\nViewing         {POSITION_CHANGED}" if e.position_changed else ""),
            f"Updates         {rate:.1f} per second; {e.valid_updates} of {e.updates} valid "
            + (f"({e.valid_updates / e.updates:.0%})" if e.updates else ""),
        ]
        if c is None:
            lines.append("Calibration     none")
        else:
            ev = c.summary.get("evaluation", {})
            lines.append(
                f"Calibration     {c.created}, {c.model.to_dict()['kind']}; fit "
                f"{c.summary.get('loto_median_px', '?')} px (left-out targets)"
                + (
                    f"; accuracy check {ev.get('fixation', {}).get('median_px')} px fixation, "
                    f"{ev.get('per_sample', {}).get('median_px')} px per sample"
                    if ev
                    else "; no accuracy check"
                )
                + (f"; NOT USED: {self.calibration_issue}" if self.calibration_issue else "")
            )
        vp = self.video_point
        lines.append(
            "Video mapping   "
            + (
                f"u {vp.u:.2f} v {vp.v:.2f} ({'inside' if vp.inside else 'outside'} the Short)"
                if vp is not None
                else "no point"
            )
        )
        heat = self.layer.heat_local
        paint = list(self.layer.paint_ms)
        lines.append(
            f"Heatmap         {heat.mode}, {heat.total_s:.1f} s accumulated, kernel "
            f"{heat.sigma:.2f} of the video; overlay paint "
            + (f"{np.median(paint):.2f} ms median, {max(paint):.2f} ms max" if paint else "n/a")
        )
        remote = self.layer.remote
        lines.append(
            "Friend's gaze   "
            + (
                f"{remote.name}, last {time.perf_counter() - remote.t:.1f} s ago"
                if remote is not None
                else "none"
            )
            + f"; sent {self.sent} positions"
        )
        host = getattr(self.window.services, "_coop_host", None)
        if host is not None and host.active:
            dropped = ", ".join(f"{n} {why}" for why, n in sorted(host.gaze.dropped.items()))
            lines.append(
                f"Received gaze   accepted {host.gaze.accepted}; dropped: {dropped or 'none'}"
            )
        return "\n".join(lines)


# ---------------------------------------------------------------------- pure helpers


def fit_calibration(
    samples: list[cal.Sample], info: store.ScreenInfo, camera: store.CameraInfo | None
) -> tuple[store.Calibration, dict]:
    """Gaze Engine 2.0 model from Calibration 2.0 samples (targets in screen pixels).

    The sweep samples carry the group after the last dot. Dots: MAD-cleaned; a dot with fewer
    than ``MIN_SAMPLES_PER_TARGET`` clean samples is left out; at least three quarters of the
    dots are needed. The per-axis inputs and regularization are chosen by leave-one-dot-out
    cross-validation on these samples (``AxisModel``)."""
    # The sweep shares the centre dot's position, so the distinct positions are the dots; the
    # sweep's group is the one after the last dot (TargetWindow).
    dots = len({s.point_px for s in samples})
    sweep_group = dots
    dot_samples = [s for s in samples if s.target != sweep_group]
    kept, counts = cal.clean(dot_samples)
    sweep = [s for s in samples if s.target == sweep_group]
    sweep = [s for s in sweep if s.features is not None and s.features.valid]
    per = {t: sum(1 for s in kept if s.target == t) for t in {s.target for s in kept}}
    good = [t for t, n in per.items() if n >= cal.MIN_SAMPLES_PER_TARGET]
    needed = cal.min_targets(dots)
    if len(good) < needed:
        raise ValueError(
            f"{cal.Feedback.INSUFFICIENT}: usable eye observations at only {len(good)} of "
            f"{dots} dots ({counts['gated']} rejected by the quality gate, {counts['no_face']} "
            "without a face)"
        )
    kept = [s for s in kept if s.target in good] + sweep
    features, targets, groups = cal.arrays(kept)
    model = AxisModel(sweep_group=sweep_group if sweep else None)
    model.fit(features, targets, groups)
    # Leave-one-dot-out error of the chosen inputs (calibration data, not an independent
    # accuracy): the fixation-level distance between each left-out dot and its prediction.
    errors = []
    for g in good:
        train = groups != g
        m = AxisModel(
            x_candidates=(model.x.names,),  # type: ignore[union-attr]
            y_candidates=(model.y.names,),  # type: ignore[union-attr]
            sweep_group=model.sweep_group,
        )
        m.fit(
            [f for f, keep in zip(features, train, strict=True) if keep],
            targets[train],
            groups[train],
        )
        test = [f for f, keep in zip(features, ~train, strict=True) if keep]
        p = np.nanmean(m.predict_many(test, checked=False), axis=0)
        errors.append(float(np.linalg.norm(p - targets[~train][0])))
    loto = float(np.median(errors))
    diagonal = math.hypot(info.width, info.height)
    label, problems = cal.assess(dot_samples, loto / diagonal)
    faces = features
    summary = {
        "engine": 2,
        "inputs": model.inputs,
        "loto_median_px": round(loto, 1),
        "loto_share_of_diagonal": round(loto / diagonal, 3),
        "targets": len(good),
        "dots": dots,
        "samples": len(features),
        "head_sweep_samples": len(sweep),
        "rejected": {k: counts[k] for k in ("no_face", "gated", "outliers")},
        "physical_size_known": info.px_per_cm is not None,
        "quality": label,
        "problems": problems,
        "face": {
            "scale": round(float(np.median([f.face_scale for f in faces])), 4),
            "x": round(float(np.median([f.face_x for f in faces])), 4),
            "y": round(float(np.median([f.face_y for f in faces])), 4),
        },
    }
    calibration = store.Calibration(
        model=model,
        screen=info,
        camera=camera or store.CameraInfo(0, 0, 0),
        created=datetime.now().isoformat(timespec="minutes"),
        summary=summary,
    )
    return calibration, summary


def evaluate(
    calibration: store.Calibration,
    samples: list[cal.Sample],
    info: store.ScreenInfo,
    grid: list[tuple[float, float]],
    video_rect: tuple[float, float, float, float] | None,
) -> dict:
    """Accuracy on the check's points: per sample and at fixation level (mean per point)."""
    model = calibration.model
    screen = (info.width, info.height)
    rows, truth, keys = [], [], []
    for s in samples:
        point = model.predict(s.features) if s.features is not None and s.features.valid else None
        rows.append(point if point is not None else (math.nan, math.nan))
        truth.append(s.point_px)
        keys.append(s.point_px)
    pred = np.array(rows, dtype=float).reshape(-1, 2)
    true = np.array(truth, dtype=float).reshape(-1, 2)
    grid_set = {tuple(p) for p in grid}
    on_grid = np.array([tuple(k) in grid_set for k in keys], dtype=bool)
    out: dict = {"per_sample": cal.metrics(pred[~on_grid], true[~on_grid], screen, video_rect)}
    fix_p, fix_t, fix_g = [], [], []
    for key in dict.fromkeys(keys):
        sel = np.array([k == key for k in keys]) & ~np.isnan(pred).any(axis=1)
        if sel.sum() >= 3:
            fix_p.append(pred[sel].mean(axis=0))
            fix_t.append(key)
            fix_g.append(tuple(key) in grid_set)
    fp, ft, fg = np.array(fix_p).reshape(-1, 2), np.array(fix_t).reshape(-1, 2), np.array(fix_g)
    points = point_results([tuple(k) for k in keys], [tuple(r) for r in pred.tolist()], grid_set)
    spreads = [p["spread_px"] for p in points if "spread_px" in p]
    out["jitter_px"] = round(float(np.median(spreads)), 1) if spreads else None
    out["points"] = points
    if len(fp):
        out["fixation"] = cal.metrics(fp[~fg], ft[~fg], screen, video_rect)
        if video_rect is not None and fg.any():
            video = cal.metrics(fp[fg], ft[fg], screen, video_rect)
            out["video_grid"] = video
            out["video_relative_median"] = video.get("video_relative_median")
    out["samples"] = len(samples)
    out["tracking_availability"] = (
        round(float((~np.isnan(pred).any(axis=1)).mean()), 3) if len(pred) else 0.0
    )
    fixation_share = out.get("fixation", {}).get("median_share_of_diagonal")
    out["quality"] = cal.quality_label(fixation_share, 1.0)
    return out


def describe(calibration: store.Calibration) -> str:
    s = calibration.summary
    if s.get("engine") == 2:
        lines = [
            f"{s.get('quality', '?')}. Estimated from the {s.get('dots')} calibration dots "
            f"themselves: {s.get('loto_median_px')} px typical error when each dot is left out "
            "in turn (not an independent accuracy; run the accuracy check for that)."
        ]
        for problem in s.get("problems", []):
            lines.append(f"{problem}: {cal.ADVICE.get(problem, '')}")
    else:
        lines = [
            f"Calibration: {s.get('quality', '?')} (estimated from the calibration dots "
            f"themselves: {s.get('loto_median_px')} px median when each dot is left out in "
            "turn). Made with the Brief 011 engine: recalibrate to use Gaze Engine 2.0."
        ]
    ev = s.get("evaluation")
    if ev:
        fix = ev.get("fixation", {})
        lines.append(
            f"Accuracy check on {fix.get('samples', '?')} other points: "
            f"typical error {fix.get('median_px')} px when looking at a point for a moment "
            f"(left-right {fix.get('x_median_abs_px')} px, up-down "
            f"{fix.get('y_median_abs_px')} px); the right third of the screen "
            f"{fix.get('vertical_thirds_accuracy', 0):.0%} and the right ninth "
            f"{fix.get('region_3x3_accuracy', 0):.0%} of the time; tracking available "
            f"{ev.get('tracking_availability', 0):.0%}."
        )
        grid = ev.get("video_grid")
        if grid:
            thirds = grid.get("video_vertical_thirds_accuracy", 0)
            ninths = grid.get("video_region_3x3_accuracy", 0)
            lines.append(
                f"Inside the Short: the right third {thirds:.0%} and the right one of 9 regions "
                f"{ninths:.0%} of the time."
            )
    else:
        lines.append(
            "Run the accuracy check to measure it on points that were not used to calibrate."
        )
    lines.append("One person, one session: an estimate for you now, not a general accuracy figure.")
    return "\n\n".join(lines)


__all__ = ["GazeController", "Qt", "describe", "evaluate", "fit_calibration", "screen_info"]
