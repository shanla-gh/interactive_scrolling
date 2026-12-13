"""Defect (found in the Brief 016A architecture audit): "Copy diagnostics" always failed.

``MainWindow._performance_summary`` called ``pipeline.gesture_ms_mean()``, but
``gesture_ms_mean`` is a property, so the call raised ``TypeError`` (``'NoneType' object is not
callable``) inside the Qt slot and nothing was copied or saved. Fix: read the property.
"""

from __future__ import annotations

from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from tests.helpers import camera_factory


def test_copy_diagnostics_copies_and_saves(qtbot, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=None,
        services=offline_services(),
    )
    qtbot.addWidget(window)
    monkeypatch.setattr(window, "_data_folder", lambda: tmp_path)
    summary = window._performance_summary()
    assert "ui_stalls" in summary
    # Brief 016A: the engine's measured module states travel with the report.
    assert {m["name"] for m in summary["vision_modules"]} >= {"camera", "hand", "motion"}
    window.copy_diagnostics()
    assert '"' in window.last_diagnostics_text
    assert list((tmp_path / "diagnostics").iterdir())
