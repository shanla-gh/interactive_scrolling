"""Director-approved sliding toggle (Brief 012, M88): one pill-shaped track, one round thumb.

``SlidingToggle`` takes two or more positions, left to right. The thumb slides to the chosen
position in a short animation (150 ms, a property animation on the UI thread's timer - it
never blocks). The active position is shown by the thumb's place *and* by its name printed
next to the track, so it never depends on colour alone. Optional per-position swatches (the
theme colours) are drawn as small marks inside the track.

Interaction: click a position; drag the thumb and release (it settles on the nearest
position); keyboard Left / Right / Home / End when focused (a focus ring shows keyboard
focus). ``selected`` is emitted only for a user choice; ``set_value`` moves the thumb without
emitting (settings loaded, another control changed the theme).

Used for the theme (Black - Gray - White, this order) and prepared for the future
Doomscroll / Watch workspace switch, which is not shown until Watch Studio exists.
"""

from __future__ import annotations

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QFontMetrics, QKeyEvent, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from interactive_scrolling.ui import theme
from interactive_scrolling.ui.motion_preference import reduced_motion

TRACK_H = 22
THUMB_D = 18
SEGMENT_W = 26

ANIMATION_MS = 150
"""Skipped when Windows' animation effects are off (``motion_preference``)."""


class SlidingToggle(QWidget):
    selected = Signal(object)

    def __init__(
        self,
        options: list[tuple[object, str, str]],
        parent: QWidget | None = None,
        swatches: dict[object, str] | None = None,
        show_label: bool = True,
    ) -> None:
        super().__init__(parent)
        if len(options) < 2:
            raise ValueError("a sliding toggle needs at least two positions")
        self.options = list(options)
        self.keys = [k for k, _, _ in options]
        self.swatches = swatches or {}
        self.show_label = show_label
        self._index = 0
        self._pos = 0.0
        """Thumb position as a fractional index (animated)."""
        self._drag_x: float | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._animation = QPropertyAnimation(self, b"thumbPos", self)
        self._animation.setDuration(ANIMATION_MS)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._update_accessibility()

    # ------------------------------------------------------------------ value

    @property
    def value(self) -> object:
        return self.keys[self._index]

    @property
    def index(self) -> int:
        return self._index

    def label_of(self, key: object) -> str:
        return next(text for k, text, _ in self.options if k == key)

    def set_value(self, key: object, animate: bool = True) -> None:
        if key not in self.keys:
            return
        self._move_to(self.keys.index(key), animate)

    def select(self, key: object) -> None:
        """A user choice (also used by tests and keyboard): moves and emits ``selected``."""
        if key not in self.keys:
            return
        changed = self.keys.index(key) != self._index
        self._move_to(self.keys.index(key), True)
        if changed:
            self.selected.emit(key)

    def _move_to(self, index: int, animate: bool) -> None:
        self._index = index
        self._animation.stop()
        if animate and self.isVisible() and not reduced_motion():
            self._animation.setStartValue(self._pos)
            self._animation.setEndValue(float(index))
            self._animation.start()
        else:
            self._set_pos(float(index))
        self._update_accessibility()
        self.update()

    def _get_pos(self) -> float:
        return self._pos

    def _set_pos(self, value: float) -> None:
        self._pos = float(value)
        self.update()

    thumbPos = Property(float, _get_pos, _set_pos)  # noqa: N815 - Qt property name

    def _update_accessibility(self) -> None:
        _, text, tip = self.options[self._index]
        self.setAccessibleDescription(f"{text} selected")
        self.setToolTip(
            " - ".join(t for _, t, _ in self.options) + f"\nSelected: {text}. {tip}".rstrip()
        )

    # ------------------------------------------------------------------ geometry

    def _track(self) -> QRectF:
        width = SEGMENT_W * len(self.keys)
        return QRectF(2, (self.height() - TRACK_H) / 2, width, TRACK_H)

    def _centre_x(self, pos: float) -> float:
        track = self._track()
        return track.x() + SEGMENT_W * (pos + 0.5)

    def _index_at(self, x: float) -> int:
        track = self._track()
        i = int((x - track.x()) // SEGMENT_W)
        return max(0, min(len(self.keys) - 1, i))

    def _label_width(self) -> int:
        if not self.show_label:
            return 0
        metrics = QFontMetrics(self.font())
        return 10 + max(metrics.horizontalAdvance(t) for _, t, _ in self.options)

    def sizeHint(self) -> QSize:
        return QSize(4 + SEGMENT_W * len(self.keys) + self._label_width(), TRACK_H + 6)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    # ------------------------------------------------------------------ input

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._track().adjusted(
            -2, -4, 2, 4
        ).contains(event.position()):
            self._drag_x = event.position().x()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_x is not None:
            track = self._track()
            pos = (event.position().x() - track.x()) / SEGMENT_W - 0.5
            self._animation.stop()
            self._set_pos(max(0.0, min(len(self.keys) - 1.0, pos)))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._drag_x is not None:
            self._drag_x = None
            self.select(self.keys[self._index_at(event.position().x())])
            if self._pos != float(self._index):  # released on the current position
                self._move_to(self._index, True)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        last = len(self.keys) - 1
        target = {
            Qt.Key.Key_Left: max(0, self._index - 1),
            Qt.Key.Key_Right: min(last, self._index + 1),
            Qt.Key.Key_Home: 0,
            Qt.Key.Key_End: last,
        }.get(Qt.Key(key))
        if target is None:
            super().keyPressEvent(event)
            return
        self.select(self.keys[target])
        event.accept()

    # ------------------------------------------------------------------ painting

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        t = theme.tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = self._track()
        radius = TRACK_H / 2
        painter.setPen(QPen(QColor(t.border), 1))
        painter.setBrush(QColor(t.raised))
        painter.drawRoundedRect(track, radius, radius)
        # Position marks: a theme swatch (or a small dot) at every position.
        for i, key in enumerate(self.keys):
            centre = QPointF(self._centre_x(i), track.center().y())
            colour = self.swatches.get(key)
            if colour:
                painter.setPen(QPen(QColor(t.text_muted), 1))
                painter.setBrush(QColor(colour))
                painter.drawEllipse(centre, 4.5, 4.5)
            else:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(t.text_subtle))
                painter.drawEllipse(centre, 2.0, 2.0)
        # The thumb.
        centre = QPointF(self._centre_x(self._pos), track.center().y())
        painter.setPen(QPen(QColor(t.on_accent), 1.5))
        painter.setBrush(QColor(t.accent))
        painter.drawEllipse(centre, THUMB_D / 2, THUMB_D / 2)
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(t.focus), 2))
            painter.drawRoundedRect(track.adjusted(-2, -2, 2, 2), radius + 2, radius + 2)
        if self.show_label:
            painter.setPen(QColor(t.text))
            area = QRectF(track.right() + 8, 0, self.width() - track.right() - 8, self.height())
            painter.drawText(
                area,
                int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                self.label_of(self.value),
            )
        painter.end()


THEME_ORDER = (
    ("black", "Black", "Dark theme"),
    ("gray", "Gray", "Neutral gray theme"),
    ("white", "White", "Light theme"),
)
"""Mandatory order (Director): left Black, centre Gray, right White."""


def theme_toggle(parent: QWidget | None = None) -> SlidingToggle:
    swatches = {name: theme.THEMES[name].bg for name, _, _ in THEME_ORDER}
    toggle = SlidingToggle(list(THEME_ORDER), parent, swatches=swatches)
    toggle.setAccessibleName("Theme")
    return toggle


WORKSPACES = (
    ("doomscroll", "Doomscroll", "Shorts workspace"),
    ("watch", "Watch", "Long-form Watch Studio (not available yet)"),
)
"""Prepared two-position workspace switch (CP 88.3). Not placed in any window until Watch
Studio exists: a switch to an unimplemented workspace is not shown."""
