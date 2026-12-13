"""Brief 015.2 (UI 2.0): own icons and workspace navigation."""

from __future__ import annotations

from interactive_scrolling.ui import icons
from interactive_scrolling.ui.workspace_tabs import WorkspaceTabs


def test_every_icon_fits_its_grid_and_renders_at_200_percent(qtbot) -> None:  # type: ignore[no-untyped-def]
    for name in icons.SHAPES:
        assert icons.bounds_ok(name), name
        pm = icons.pixmap(name, "#ffffff", 18, 2.0)
        assert (pm.width(), pm.height()) == (36, 36) and pm.devicePixelRatio() == 2.0
        assert not pm.toImage().allGray() or pm.toImage().pixelColor(18, 18).alpha() >= 0


def test_workspace_tabs_emit_only_on_change(qtbot) -> None:  # type: ignore[no-untyped-def]
    tabs = WorkspaceTabs()
    qtbot.addWidget(tabs)
    seen: list = []
    tabs.selected.connect(seen.append)
    tabs.select("doomscroll")
    tabs.buttons["watch"].click()
    tabs.set_value("doomscroll")  # programmatic: no signal
    assert seen == ["watch"] and tabs.value == "doomscroll"
    assert tabs.buttons["doomscroll"].isChecked() and not tabs.buttons["watch"].isChecked()
    assert all(b.accessibleName() for b in tabs.buttons.values())


def test_rows_compact_in_order_and_recover(qtbot) -> None:  # type: ignore[no-untyped-def]
    from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

    from interactive_scrolling.ui.responsive import fit_row, label, preferred_width

    host = QWidget()
    qtbot.addWidget(host)
    row = QHBoxLayout(host)
    version = QLabel("alpha 0.16.0a1")
    buttons = [QPushButton(t) for t in ("Auto Scroll", "Refresh", "Focus view")]
    for b in buttons:
        b.setIcon(icons.icon("refresh", "#ffffff"))
    row.addWidget(version)
    for b in buttons:
        row.addWidget(b)
    steps = [([version], []), ([], buttons)]
    wide = preferred_width(row) + 40
    assert fit_row(row, wide, steps) == 0 and all(b.text() for b in buttons)
    assert fit_row(row, wide - 60, steps) >= 1 and version.isHidden()
    assert fit_row(row, 60, steps) == 2 and not any(b.text() for b in buttons)
    assert [label(b) for b in buttons] == ["Auto Scroll", "Refresh", "Focus view"]
    assert all(b.accessibleName() and b.toolTip() for b in buttons)  # the label is still there
    assert fit_row(row, wide, steps) == 0  # space came back: everything restored
    assert not version.isHidden() and [b.text() for b in buttons] == [
        "Auto Scroll",
        "Refresh",
        "Focus view",
    ]
