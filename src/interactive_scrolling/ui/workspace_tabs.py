"""Workspace navigation (Brief 015.2, UI 2.0): Doomscroll / Watch as text tabs with icons.

It sits at the left of the top bar, next to the product name, and is styled as navigation.
That keeps it visibly different from the display preferences on the right (theme capsule,
Studio / Broadcast). Same API as ``SlidingToggle``: ``select``, ``set_value``, ``value``,
``selected``.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QPushButton, QWidget

from interactive_scrolling.ui import icons

TABS = (
    ("doomscroll", "Doomscroll", "Shorts in your browser, controlled by your hand"),
    ("watch", "Watch", "Watch Studio: YouTube videos together, with a shared queue"),
)


class WorkspaceTabs(QFrame):
    selected = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("workspaceTabs")
        self.setAccessibleName("Workspace")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, text, tip in TABS:
            b = QPushButton(text)
            b.setObjectName("workspaceTab")
            b.setCheckable(True)
            b.setToolTip(tip)
            b.setAccessibleName(f"{text} workspace")
            b.setIconSize(QSize(16, 16))
            b.clicked.connect(lambda _c=False, k=key: self.select(k))
            self.group.addButton(b)
            layout.addWidget(b)
            self.buttons[key] = b
        self._value = TABS[0][0]
        self.buttons[self._value].setChecked(True)

    @property
    def value(self) -> str:
        return self._value

    def set_value(self, key: str, animate: bool = False) -> None:
        if key in self.buttons:
            self._value = key
            self.buttons[key].setChecked(True)

    def select(self, key: str) -> None:
        if key in self.buttons:
            changed = key != self._value
            self.set_value(key)
            if changed:
                self.selected.emit(key)

    def apply_theme(self, text: str, accent: str) -> None:
        for key, b in self.buttons.items():
            b.setIcon(icons.icon(key, accent if key == self._value else text))
