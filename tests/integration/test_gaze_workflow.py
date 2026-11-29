"""Gaze calibration workflow, video mapping and heatmap in the window (Brief 011).

Synthetic observations (``scripts/gaze_simulator.py``) check the mechanics; they are never an
accuracy result for people. Replaces the Brief 010 accuracy-check tests (test_gaze_check.py):
the same guarantees - each face result is counted once, evaluation points are separate from
calibration points, Esc cancels, nothing moves the cursor or touches gesture control.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from interactive_scrolling.actions.types import ControlMode  # noqa: E402
from interactive_scrolling.config.settings import AppSettings  # noqa: E402
from interactive_scrolling.gaze import calibration as cal  # noqa: E402
from interactive_scrolling.gaze import calibration_store as store  # noqa: E402
from interactive_scrolling.gaze.features import extract  # noqa: E402
from interactive_scrolling.services import offline_services  # noqa: E402
from interactive_scrolling.ui.gaze_calibration import (  # noqa: E402
    TargetWindow,
    accuracy_points,
    calibration_points,
)
from interactive_scrolling.ui.gaze_controller import (  # noqa: E402
    describe,
    evaluate,
    fit_calibration,
)
from interactive_scrolling.ui.main_window import MainWindow  # noqa: E402
from tests.helpers import camera_factory  # noqa: E402

FACE = (ROOT / "models" / "face_landmarker.task").is_file()
needs_face = pytest.mark.skipif(not FACE, reason="face model not downloaded (synthetic mesh)")
SCREEN = store.ScreenInfo("test", 0, 0, 1920, 1080, 1.0, 345.0, 194.0)


class Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def run(window: TargetWindow, clock: Clock, state: dict) -> None:
    window.start(full_screen=False)
    window.timer.stop()
    while window.index < window.steps:
        clock.t += 1 / 15
        state["ts"] += 1
        window.tick()
        window.tick()  # the same face result again: not counted twice


def test_target_window_counts_each_face_result_once_and_is_passive(qtbot) -> None:
    clock = Clock()
    state = {"ts": 0}
    points = calibration_points(1920, 1080)
    assert len(points) == 13  # Calibration 2.0
    window = TargetWindow(
        lambda: (state["ts"], None),
        points,
        "Calibration",
        sweep=True,
        clock=clock,
        sweep_group=len(points),
    )
    qtbot.addWidget(window)
    results: list[object] = []
    window.finished.connect(results.append)
    cursor = QCursor.pos()
    run(window, clock, state)
    samples = results[0]
    assert isinstance(samples, list)
    per_target = sum(1 for s in samples if s.target == 0)
    assert 14 <= per_target <= 16  # (1.6 - 0.6 s) at 15 results per second
    assert any(s.target == 13 for s in samples)  # the head-sweep step
    assert min(s.target for s in samples) == 0  # nothing recorded during the lead-in
    assert QCursor.pos() == cursor


def test_escape_cancels(qtbot) -> None:
    window = TargetWindow(lambda: None, calibration_points(800, 600), "Calibration", clock=Clock())
    qtbot.addWidget(window)
    results: list[object] = []
    window.finished.connect(results.append)
    window.start(full_screen=False)
    qtbot.keyClick(window, Qt.Key.Key_Escape)
    assert results == [None]


def test_accuracy_points_are_separate_and_include_the_video_grid() -> None:
    points, grid = accuracy_points(1920, 1080, (660, 7, 600, 1066))
    assert len(points) == len(cal.ACCURACY_POINTS) + 9 and len(grid) == 9
    calibration = set(calibration_points(1920, 1080))
    assert not calibration & set(points)
    assert not set(cal.ACCURACY_POINTS) & set(cal.CALIBRATION_POINTS_2)
    assert len(cal.ACCURACY_POINTS) == 8


def _synthetic_session():  # type: ignore[no-untyped-def]
    from gaze_simulator import Noise, Pose, Setup, Simulator

    sim = Simulator(Setup(), noise=Noise(0.3, 0.4, 0.75, seed=4))
    rng = np.random.default_rng(4)
    aspect = 720 / 1280

    def collect(points, group_of, sweep=False):  # type: ignore[no-untyped-def]
        out = []
        for index, point in enumerate(points):
            for _ in range(15):
                pose = Pose(head_x_cm=rng.normal(0, 0.4), yaw_deg=rng.normal(0, 1))
                out.append(
                    cal.Sample(group_of(index), point, extract(sim.observe(point, pose), aspect))
                )
        if sweep:
            centre = (960.0, 540.0)
            for i in range(40):
                phase = 2 * math.pi * i / 40
                pose = Pose(head_x_cm=5 * math.sin(phase), yaw_deg=10 * math.sin(phase + 1))
                out.append(
                    cal.Sample(len(points), centre, extract(sim.observe(centre, pose), aspect))
                )
        return out

    calibration = collect(calibration_points(1920, 1080), lambda i: i, sweep=True)
    points, grid = accuracy_points(1920, 1080, (660, 7, 600, 1066))
    check = collect(points, lambda i: i)
    return calibration, check, grid


@needs_face
def test_calibration_and_accuracy_check_on_synthetic_observations() -> None:
    calibration_samples, check_samples, grid = _synthetic_session()
    calibration, summary = fit_calibration(
        calibration_samples, SCREEN, store.CameraInfo(0, 1280, 720)
    )
    assert summary["targets"] == 13
    assert summary["head_sweep_samples"] > 0
    assert summary["engine"] == 2
    assert summary["quality"] in vars(cal.Feedback).values()
    evaluation = evaluate(calibration, check_samples, SCREEN, grid, (660, 7, 600, 1066))
    assert evaluation["fixation"]["median_px"] < 250
    assert "video_grid" in evaluation and evaluation["tracking_availability"] > 0.8
    calibration.summary["evaluation"] = evaluation
    text = describe(calibration)
    assert "One person, one session" in text and "Inside the Short" in text
    again = store.Calibration.from_dict(calibration.to_dict())
    f = check_samples[0].features
    assert np.allclose(again.predict_global(f), calibration.predict_global(f))


def test_too_few_usable_samples_refuse_to_calibrate() -> None:
    samples = [cal.Sample(i, (100.0 * i, 100.0), None) for i in range(9) for _ in range(10)]
    with pytest.raises(ValueError, match="usable eye observations"):
        fit_calibration(samples, SCREEN, None)


def test_calibration_validity_and_storage(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from interactive_scrolling.gaze.models import PhysicalModel

    calibration = store.Calibration(
        PhysicalModel(), SCREEN, store.CameraInfo(0, 1280, 720), "2026-11-29T10:00"
    )
    assert calibration.validity([SCREEN], store.CameraInfo(0, 1280, 720)) == (True, "")
    moved = store.ScreenInfo("test", 0, 0, 2560, 1440, 1.0, 345.0, 194.0)
    assert not calibration.validity([moved], None)[0]
    assert "not connected" in calibration.validity([], None)[1]
    assert "camera" in calibration.validity([SCREEN], store.CameraInfo(1, 1280, 720))[1]
    store.save(tmp_path, calibration)
    loaded = store.load(tmp_path)
    assert loaded is not None and loaded.screen == SCREEN
    text = (tmp_path / store.FILE_NAME).read_text(encoding="utf-8")
    assert "samples" not in text.replace('"samples":', "")  # coefficients only, no sample lists
    assert store.delete(tmp_path) and store.load(tmp_path) is None


def test_window_refuses_gaze_work_without_camera_and_touches_no_control(qtbot) -> None:
    services = offline_services()
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=None,
        services=services,
        face_factory=lambda: object(),
    )
    qtbot.addWidget(window)
    assert window.calibrate_gaze() is False
    assert "Start the camera first" in window.control_bar.last_chip.text()
    assert window.check_gaze_accuracy() is False  # no calibration yet
    assert services.dispatcher.mode is ControlMode.TRACKING_ONLY


def test_a_gaze_error_switches_gaze_off_and_nothing_else(qtbot) -> None:
    services = offline_services()
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=None,
        services=services,
        face_factory=lambda: object(),
    )
    qtbot.addWidget(window)
    gaze = window.gaze_ui

    def broken(frame):  # type: ignore[no-untyped-def]
        raise RuntimeError("simulated gaze failure")

    gaze._on_frame = broken  # type: ignore[method-assign]
    window.set_control_mode(ControlMode.GESTURE_TEST)
    window.start_camera()
    qtbot.waitUntil(lambda: window.video.frame is not None, timeout=5000)
    qtbot.waitUntil(lambda: bool(gaze.failed), timeout=3000)
    qtbot.wait(300)
    assert window.video.frame is not None  # the camera view keeps updating
    assert services.dispatcher.mode is ControlMode.GESTURE_TEST
    assert "STOPPED after an error" in gaze.diagnostics()
    window.stop_camera()


def test_a_saved_gaze_view_starts_the_face_worker_at_launch(qtbot) -> None:
    """Brief 011 regression: the face worker was decided before the gaze controller existed,
    so a saved gaze view (or sharing) left the gaze display without face results after a
    restart."""
    from dataclasses import replace

    services = offline_services()
    services.user_settings = replace(
        services.user_settings,
        effects=replace(services.user_settings.effects, gaze_view="point_heatmap"),
    )
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=None,
        services=services,
        face_factory=lambda: object(),
    )
    qtbot.addWidget(window)
    assert window.gaze_ui.engine.enabled
    assert window.face_worker is not None and window.face_worker.enabled


@needs_face
def test_the_calibration_result_closes_with_escape(qtbot) -> None:
    """Brief 011: the result box had no escape button, so Esc and the close button did nothing."""
    from PySide6.QtWidgets import QApplication, QMessageBox

    calibration_samples, _, _ = _synthetic_session()
    calibration, _ = fit_calibration(calibration_samples, SCREEN, None)
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=None,
        services=offline_services(),
        face_factory=lambda: object(),
    )
    qtbot.addWidget(window)
    window.gaze_ui._result_dialog(calibration)
    boxes = [w for w in QApplication.topLevelWidgets() if isinstance(w, QMessageBox)]
    box = next(b for b in boxes if b.isVisible())
    assert box.escapeButton() is not None
    qtbot.keyClick(box, Qt.Key.Key_Escape)
    qtbot.waitUntil(lambda: not box.isVisible(), timeout=2000)


def test_diagnostics_show_the_friends_accepted_and_dropped_positions(qtbot) -> None:
    services = offline_services()
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=None,
        services=services,
        face_factory=lambda: object(),
    )
    qtbot.addWidget(window)
    window.host_coop("Host", 0, "127.0.0.1")
    try:
        host = services._coop_host  # type: ignore[attr-defined]
        host.gaze.drop("too old")
        assert "accepted 0; dropped: 1 too old" in window.gaze_ui.diagnostics()
    finally:
        services.end_coop()
    assert "accepted" not in window.gaze_ui.diagnostics()


@pytest.mark.parametrize("mode", ["short", "recent"])
def test_a_trail_never_continues_onto_another_short(qtbot, mode: str) -> None:
    """Brief 012 (CP 81.3): in the recent-viewing heatmap mode the trail used to survive a
    Short change and connect the old Short's positions to the new one."""
    from types import SimpleNamespace

    window = MainWindow(
        AppSettings(), camera_factory=camera_factory(), tracker_factory=None,
        services=offline_services(),
    )  # fmt: skip
    qtbot.addWidget(window)
    gaze = window.gaze_ui
    gaze.layer.heat_local.mode = mode
    gaze.on_status(SimpleNamespace(preview_short="aaaa"))
    for i in range(5):
        gaze.layer.local.add(i * 0.1, 0.2 + 0.1 * i, 0.5, True)
    assert len(gaze.layer.local.trail) == 5
    gaze.on_status(SimpleNamespace(preview_short="bbbb"))
    assert len(gaze.layer.local.trail) == 0
    assert gaze.layer.local.point is None
