"""Defect (found in Brief 016A while measuring the combined workload): the camera and eye
details in Diagnostics never refreshed.

Since the three-tab console (6649c7d) the camera and eye detail texts live inside the
**Tracking** tab, but ``MainWindow._refresh_diagnostics`` refreshed them only while a tab named
"Camera" or "Eye tracking" was current - tabs that no longer exist. Both texts stayed empty.
"""

from __future__ import annotations

from tests.integration.test_normal_mode_ui import make_window


def test_camera_and_eye_details_refresh_on_the_tracking_tab(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = make_window(qtbot)
    window.console.set_expanded(True)
    tabs = window.console.tabs
    tabs.setCurrentIndex(next(i for i in range(tabs.count()) if tabs.tabText(i) == "Tracking"))
    assert window.console.showing
    window._refresh_diagnostics()
    camera = window.camera_details.text()
    assert camera.startswith("Requested")
    assert "Vision engine (CVE 1.0)" in camera  # Brief 016A module status
    assert window.eye_details.text()
