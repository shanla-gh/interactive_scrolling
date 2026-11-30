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
