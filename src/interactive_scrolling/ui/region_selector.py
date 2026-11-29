"""Mark where the shared Short is on the screen (Doomscroll Together guest, Brief 011).

A guest watches the host's feed in a screen-sharing window (Discord or similar), whose size
and place this app cannot know. The guest drags a rectangle around the Short; the guest's gaze
is then sent relative to that rectangle. The overlay is a translucent window: it does not
capture, read or store anything on the screen. If the sharing window moves or changes size,
the guest marks the Short again (Settings, Eye tracking).
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

MIN_SIZE = 60


class RegionSelector(QWidget):
    selected = Signal(object)
    """(x, y, width, height) in global logical pixels, or None when cancelled."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            parent,
            Qt.WindowType.Window
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._start: QPointF | None = None
        self._rect: QRectF | None = None

    def mousePressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self._start = event.position()
        self._rect = QRectF(self._start, self._start)
        self.update()

    def mouseMoveEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if self._start is not None:
            self._rect = QRectF(self._start, event.position()).normalized()
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self._start = None
        self.update()

    def keyPressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            self.selected.emit(None)
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.valid():
            self.confirm()

    def valid(self) -> bool:
        r = self._rect
        return r is not None and r.width() >= MIN_SIZE and r.height() >= MIN_SIZE

    def confirm(self) -> None:
        assert self._rect is not None
        origin = self.mapToGlobal(self._rect.topLeft().toPoint())
        region = (float(origin.x()), float(origin.y()), self._rect.width(), self._rect.height())
        self.close()
        self.selected.emit(region)

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        shade = QPainterPath()
        shade.addRect(QRectF(self.rect()))
        if self._rect is not None:
            hole = QPainterPath()
            hole.addRect(self._rect)
            shade = shade.subtracted(hole)
        painter.fillPath(shade, QColor(10, 12, 14, 150))
        if self._rect is not None:
            painter.setPen(QPen(QColor(96, 170, 255), 2))
            painter.drawRect(self._rect)
        font = QFont()
        font.setPointSizeF(12)
        painter.setFont(font)
        painter.setPen(QColor(241, 242, 244))
        text = (
            "Drag a rectangle exactly around the shared Short (the video only), then press Enter. "
            "Esc cancels. Nothing on the screen is captured."
        )
        painter.drawText(QRectF(30, 24, self.width() - 60, 60), int(Qt.TextFlag.TextWordWrap), text)
        painter.end()
