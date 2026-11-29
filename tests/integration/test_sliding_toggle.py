"""Director-approved sliding toggle (Brief 012, M88)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from interactive_scrolling.ui import theme
from interactive_scrolling.ui.sliding_toggle import (
    SEGMENT_W,
    WORKSPACES,
    SlidingToggle,
    theme_toggle,
)


def _centre(toggle: SlidingToggle, index: int) -> QPoint:
    return QPoint(int(toggle._centre_x(index)), toggle.height() // 2)


def test_theme_toggle_order_is_black_gray_white(qtbot) -> None:
    toggle = theme_toggle()
    qtbot.addWidget(toggle)
    assert toggle.keys == ["black", "gray", "white"]
    assert [toggle.label_of(k) for k in toggle.keys] == ["Black", "Gray", "White"]
    assert toggle.accessibleName() == "Theme"


def test_click_selects_a_position_and_the_thumb_moves(qtbot) -> None:
    toggle = theme_toggle()
    qtbot.addWidget(toggle)
    toggle.resize(toggle.sizeHint())
    toggle.show()
    chosen: list[object] = []
    toggle.selected.connect(chosen.append)
    QTest.mouseClick(toggle, Qt.MouseButton.LeftButton, pos=_centre(toggle, 2))
    assert chosen == ["white"] and toggle.value == "white"
    qtbot.waitUntil(lambda: abs(toggle.thumbPos - 2.0) < 1e-6, timeout=1000)
    QTest.mouseClick(toggle, Qt.MouseButton.LeftButton, pos=_centre(toggle, 1))
    assert chosen == ["white", "gray"]
    qtbot.waitUntil(lambda: abs(toggle.thumbPos - 1.0) < 1e-6, timeout=1000)


def test_keyboard_moves_the_thumb_and_set_value_does_not_emit(qtbot) -> None:
    toggle = theme_toggle()
    qtbot.addWidget(toggle)
    chosen: list[object] = []
    toggle.selected.connect(chosen.append)
    toggle.set_value("gray", animate=False)
    assert chosen == [] and toggle.value == "gray" and toggle.thumbPos == 1.0
    QTest.keyClick(toggle, Qt.Key.Key_Right)
    QTest.keyClick(toggle, Qt.Key.Key_Right)  # already at the right end: no second event
    assert chosen == ["white"]
    QTest.keyClick(toggle, Qt.Key.Key_Home)
    assert chosen == ["white", "black"]
    assert "Black selected" in toggle.accessibleDescription()


def test_dragging_the_thumb_settles_on_the_nearest_position(qtbot) -> None:
    toggle = theme_toggle()
    qtbot.addWidget(toggle)
    toggle.resize(toggle.sizeHint())
    toggle.show()
    chosen: list[object] = []
    toggle.selected.connect(chosen.append)
    start = _centre(toggle, 0)
    QTest.mousePress(toggle, Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseMove(toggle, start + QPoint(int(SEGMENT_W * 1.2), 0))
    QTest.mouseRelease(
        toggle, Qt.MouseButton.LeftButton, pos=start + QPoint(int(SEGMENT_W * 1.2), 0)
    )
    assert chosen == ["gray"]


def test_thumb_is_drawn_at_the_active_position_in_every_theme(qtbot) -> None:
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    toggle = theme_toggle()
    qtbot.addWidget(toggle)
    toggle.resize(toggle.sizeHint())
    try:
        for index, name in enumerate(toggle.keys):
            theme.set_theme(app, name)  # type: ignore[arg-type]
            toggle.set_value(name, animate=False)
            image = toggle.grab().toImage()
            accent = theme.tokens().accent.lower()
            centre = _centre(toggle, index)
            assert image.pixelColor(centre.x() + 5, centre.y()).name() == accent
            other = _centre(toggle, (index + 1) % 3)
            assert image.pixelColor(other.x() + 7, other.y()).name() != accent
    finally:
        theme.set_theme(app, theme.DEFAULT_THEME)  # type: ignore[arg-type]


def test_two_position_workspace_switch_is_prepared_but_marked_unavailable(qtbot) -> None:
    toggle = SlidingToggle(list(WORKSPACES))
    qtbot.addWidget(toggle)
    assert toggle.keys == ["doomscroll", "watch"]
    assert "not available" in dict((k, tip) for k, _, tip in WORKSPACES)["watch"]
