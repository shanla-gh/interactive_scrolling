"""Brief 015.2 (UI 2.0): every control is named for assistive technology and reachable by
keyboard, including in icon-only rows (where the name is the only label left)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible
from PySide6.QtWidgets import QAbstractButton, QComboBox, QLineEdit, QSlider

from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from tests.helpers import ScriptedTracker, camera_factory

INTERNAL = {
    "qt_spinbox_lineedit",
    "qt_scrollarea_hcontainer",
    "qt_scrollarea_vcontainer",
    "qt_tableview_cornerbutton",
}


def _spoken_name(w) -> str:  # type: ignore[no-untyped-def]
    """The name a screen reader receives (Qt's accessibility interface: accessible name, text,
    or a form label set as buddy)."""
    iface = QAccessible.queryAccessibleInterface(w)
    return iface.text(QAccessible.Text.Name) if iface is not None else ""


def _unnamed(root) -> list[str]:  # type: ignore[no-untyped-def]
    out = []
    controls = (
        root.findChildren(QAbstractButton)
        + root.findChildren(QComboBox)
        + root.findChildren(QLineEdit)
        + root.findChildren(QSlider)
    )
    for w in controls:
        if w.objectName() in INTERNAL:
            continue
        parent = w.parentWidget()
        if isinstance(w, QLineEdit) and isinstance(parent, QComboBox):
            continue  # an editable combo's editor is named through the combo
        if isinstance(parent, QLineEdit) and not w.objectName():
            continue  # Qt's own clear button inside a named text field
        if not _spoken_name(w) and not (isinstance(w, QLineEdit) and w.placeholderText()):
            hint = w.currentText() if isinstance(w, QComboBox) else ""
            out.append(f"{type(w).__name__} {w.objectName()!r} {hint!r} in {type(parent).__name__}")
    return out


def test_controls_are_named_and_focusable_even_icon_only(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=lambda: ScriptedTracker(),
        services=offline_services(),
    )
    qtbot.addWidget(window)
    window.resize(820, 500)  # narrow: rows go icon-only
    window.show()
    qtbot.waitExposed(window)
    window._fit_rows()
    assert window.auto_scroll_button.text() == ""  # really icon-only here
    for b in (
        window.auto_scroll_button,
        window.refresh_button,
        window.focus_button,
        *window.workspace_control.buttons.values(),
        *window.watch_panel.transport,
    ):
        assert b.accessibleName() and b.toolTip(), b
        assert b.focusPolicy() != Qt.FocusPolicy.NoFocus
    assert _unnamed(window) == []
    window.open_settings()
    assert _unnamed(window.settings_window) == []
    window.watch.shutdown()
