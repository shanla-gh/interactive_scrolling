"""Rows that stay readable when space runs out (Brief 015.2, UI 2.0).

At 175-200 % Windows scaling, the top bar and the strip under the Short no longer fit, and Qt
squeezes button text to fragments ("Doomsc", "Refresl"). ``fit_row`` instead takes compaction
steps in order until the row's preferred width fits:

1. hide secondary labels (for example the version);
2. icon-only buttons: the visible text goes, the accessible name and tooltip keep the full label;
3. hide the remaining optional labels (for example the product name).

Every step is undone when space comes back. Buttons whose text the app changes later (Auto
Scroll on / off, Mute / Unmute) call ``fit_row`` again through their owner.
"""

from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QAbstractButton, QLayout, QStackedWidget, QWidget

_FULL = "fullText"
SLACK = 16
"""Safety margin: frames and style borders take a few pixels the size hints do not show."""


def set_icon_only(button: QAbstractButton, on: bool) -> None:
    text = button.text()
    if on:
        if text:
            button.setProperty(_FULL, text)
            if not button.toolTip():
                button.setToolTip(text)
            if not button.accessibleName():
                button.setAccessibleName(text)
            button.setText("")
    else:
        full = button.property(_FULL)
        if full and not text:
            button.setText(str(full))


def label(button: QAbstractButton) -> str:
    """What the button says, whether or not its text is on show (icon-only rows)."""
    return button.text() or str(button.property(_FULL) or "")


def remember_text(button: QAbstractButton, text: str, icon_only: bool) -> None:
    """Set a button's label, keeping it hidden while the row is icon-only."""
    button.setProperty(_FULL, text)
    button.setText("" if icon_only else text)


def preferred_width(layout: QLayout) -> int:
    """The width the row needs without squeezing any text: visible widgets at their size hint
    (labels that elide on purpose at their minimum), spacers at theirs, plus spacing and
    margins."""
    m = layout.contentsMargins()
    total, count = m.left() + m.right(), 0
    for i in range(layout.count()):
        item = layout.itemAt(i)
        w = item.widget()
        if w is not None:
            if not w.isVisible() and not w.isVisibleTo(w.parentWidget() or w):
                continue
            if w.isHidden():
                continue
            elides = type(w).__name__ == "ElidedLabel"
            total += (w.minimumSizeHint() if elides else w.sizeHint()).width()
            count += 1
        elif item.spacerItem() is not None:
            total += item.spacerItem().sizeHint().width()
        elif item.layout() is not None:
            total += preferred_width(item.layout())
            count += 1
    return total + max(0, count - 1) * max(0, layout.spacing())


def fit_row(
    layout: QLayout,
    available: int,
    steps: list[tuple[list[QWidget], list[QAbstractButton]]],
) -> int:
    """Apply compaction ``steps`` (labels to hide, buttons to make icon-only) until the row's
    preferred width fits ``available``. Returns the number of steps applied."""
    for hide, icon_only in steps:  # undo everything first: space may have come back
        for w in hide:
            w.setVisible(True)
        for b in icon_only:
            set_icon_only(b, False)
    applied = 0
    for hide, icon_only in steps:
        if preferred_width(layout) + SLACK <= available:
            break
        for w in hide:
            w.setVisible(False)
        for b in icon_only:
            set_icon_only(b, True)
        applied += 1
    return applied


class CurrentPageStack(QStackedWidget):
    """A stack whose size hints are those of the page on show. Qt's stack takes the largest
    minimum of all pages, so a hidden workspace would otherwise set the window's minimum."""

    def sizeHint(self) -> QSize:
        page = self.currentWidget()
        return page.sizeHint() if page is not None else super().sizeHint()

    def minimumSizeHint(self) -> QSize:
        page = self.currentWidget()
        return page.minimumSizeHint() if page is not None else super().minimumSizeHint()
