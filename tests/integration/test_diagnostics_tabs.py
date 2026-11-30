"""Brief 015 (M134, CP 134.7): Diagnostics observes; three tabs, no configuration controls."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractSlider,
    QComboBox,
    QLineEdit,
    QScrollBar,
    QSpinBox,
)

from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from tests.helpers import ScriptedTracker, camera_factory


def test_three_observation_tabs_without_settings(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=lambda: ScriptedTracker(),
        services=offline_services(),
    )
    qtbot.addWidget(window)
    tabs = window.console.tabs
    assert [tabs.tabText(i) for i in range(tabs.count())] == [
        "Tracking",
        "Performance",
        "System && Logs",
    ]
    for i in range(tabs.count()):
        page = tabs.widget(i)
        controls = [
            w
            for kind in (QComboBox, QAbstractSlider, QSpinBox, QLineEdit)
            for w in page.findChildren(kind)
            if not isinstance(w, QScrollBar)  # scrolling, not a setting
        ]
        assert controls == [], (tabs.tabText(i), controls)
        buttons = [b.text() for b in page.findChildren(QAbstractButton) if b.text()]
        assert not any("settings" in t.lower() or "calibrat" in t.lower() for t in buttons), buttons
