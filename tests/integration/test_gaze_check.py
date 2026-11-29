"""Gaze accuracy check (Brief 010): sampling mechanics and passivity, with a synthetic source.

The synthetic source maps each target to features linearly; it checks the procedure only and
is never an accuracy result for people.
"""

from __future__ import annotations

from PySide6.QtGui import QCursor

from interactive_scrolling.actions.types import ControlMode
from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.gaze_check import GazeCheckWindow
from interactive_scrolling.ui.main_window import MainWindow
from tests.helpers import camera_factory


class Clock:
    def __init__(self) -> None:
        self.t = 100.0

    def __call__(self) -> float:
        return self.t


def test_check_samples_each_face_result_once_and_scores_separately(qtbot) -> None:
    clock = Clock()
    state = {"ts": 0}
    window: GazeCheckWindow | None = None

    def source():  # type: ignore[no-untyped-def]
        assert window is not None
        target = window.points[min(window.index, len(window.points) - 1)]
        return state["ts"], [(target.x - 0.5) * 0.4, (target.y - 0.5) * 0.3, 0.0, 0.0, 0.0]

    window = GazeCheckWindow(source, hold_s=2.0, clock=clock)
    qtbot.addWidget(window)
    reports: list[object] = []
    window.finished.connect(reports.append)
    cursor = QCursor.pos()
    window.start()
    window.timer.stop()  # driven by hand below
    while window.index < len(window.points):
        clock.t += 1 / 15
        state["ts"] += 1  # a new face result every tick
        window.tick()
        window.tick()  # the same result again: not counted twice
    assert len(reports) == 1
    report = reports[0]
    assert isinstance(report, dict) and report["result"] == "measured"
    per_target = report["evaluation_samples"] / 8
    assert 19 <= per_target <= 22  # (2.0 - 0.6 s settle) at 15 results per second
    assert report["affine_9"]["evaluation"]["median_px"] < 5
    assert QCursor.pos() == cursor  # passive: the cursor never moves


def test_escape_cancels_without_a_report(qtbot) -> None:
    from PySide6.QtCore import Qt

    window = GazeCheckWindow(lambda: None, clock=Clock())
    qtbot.addWidget(window)
    reports: list[object] = []
    window.finished.connect(reports.append)
    window.start()
    qtbot.keyClick(window, Qt.Key.Key_Escape)
    assert reports == [None]


def test_window_refuses_without_camera_and_touches_no_control(qtbot) -> None:
    services = offline_services()
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=None,
        services=services,
        face_factory=lambda: object(),
    )
    qtbot.addWidget(window)
    assert window.check_gaze_accuracy() is False
    assert "Start the camera first" in window.control_bar.last_chip.text()
    assert services.dispatcher.mode is ControlMode.TRACKING_ONLY
