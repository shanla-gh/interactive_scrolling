"""The app's own line icons (Brief 015.2, UI 2.0).

Drawn with ``QPainterPath`` on a 24-unit grid. Each icon is rendered for the widget's
device-pixel ratio and in the theme's text colour, so it stays crisp at 100-200 % scaling
and follows Black / Gray / White. No third-party or platform icon set (no SF Symbols) is used.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def _phone(p: QPainterPath) -> None:
    p.addRoundedRect(QRectF(7, 3, 10, 18), 2.5, 2.5)
    p.moveTo(11, 18)
    p.lineTo(13, 18)


def _screen(p: QPainterPath) -> None:
    p.addRoundedRect(QRectF(3, 5, 18, 12), 2, 2)
    p.moveTo(10, 8.5)
    p.lineTo(14.5, 11)
    p.lineTo(10, 13.5)
    p.closeSubpath()
    p.moveTo(8, 20)
    p.lineTo(16, 20)


def _refresh(p: QPainterPath) -> None:
    p.arcMoveTo(QRectF(5, 5, 14, 14), 60)
    p.arcTo(QRectF(5, 5, 14, 14), 60, 280)
    p.moveTo(15.5, 3.5)
    p.lineTo(15.6, 6.9)
    p.lineTo(12.2, 7.4)


def _auto_scroll(p: QPainterPath) -> None:
    for y in (5, 11):
        p.moveTo(7, y)
        p.lineTo(12, y + 5)
        p.lineTo(17, y)
    p.moveTo(7, 20)
    p.lineTo(17, 20)


def _focus(p: QPainterPath) -> None:
    for (x, y), (dx, dy) in (
        ((4, 4), (1, 1)),
        ((20, 4), (-1, 1)),
        ((4, 20), (1, -1)),
        ((20, 20), (-1, -1)),
    ):
        p.moveTo(x, y + 5 * dy)
        p.lineTo(x, y)
        p.lineTo(x + 5 * dx, y)


def _sparkle(p: QPainterPath) -> None:
    def star(cx: float, cy: float, r: float) -> None:
        p.moveTo(cx, cy - r)
        p.quadTo(cx, cy, cx + r, cy)
        p.quadTo(cx, cy, cx, cy + r)
        p.quadTo(cx, cy, cx - r, cy)
        p.quadTo(cx, cy, cx, cy - r)

    star(10, 13, 7)
    star(18, 6, 3)


def _mic(p: QPainterPath) -> None:
    p.addRoundedRect(QRectF(9, 3, 6, 11), 3, 3)
    p.moveTo(6, 11)
    p.cubicTo(6, 19, 18, 19, 18, 11)
    p.moveTo(12, 17)
    p.lineTo(12, 21)


def _mic_off(p: QPainterPath) -> None:
    _mic(p)
    p.moveTo(4, 4)
    p.lineTo(20, 20)


def _speed(p: QPainterPath) -> None:
    p.arcMoveTo(QRectF(3, 6, 18, 18), 180)
    p.arcTo(QRectF(3, 6, 18, 18), 180, -180)
    p.moveTo(12, 15)
    p.lineTo(16.5, 10.5)


def _previous(p: QPainterPath) -> None:
    p.moveTo(6, 6)
    p.lineTo(6, 18)
    p.moveTo(18, 6)
    p.lineTo(9, 12)
    p.lineTo(18, 18)
    p.closeSubpath()


def _next(p: QPainterPath) -> None:
    p.moveTo(18, 6)
    p.lineTo(18, 18)
    p.moveTo(6, 6)
    p.lineTo(15, 12)
    p.lineTo(6, 18)
    p.closeSubpath()


def _back(p: QPainterPath) -> None:
    p.arcMoveTo(QRectF(4, 4, 16, 16), 90)
    p.arcTo(QRectF(4, 4, 16, 16), 90, -300)
    p.moveTo(12, 1.5)
    p.lineTo(9, 4)
    p.lineTo(12, 6.5)


def _forward(p: QPainterPath) -> None:
    p.arcMoveTo(QRectF(4, 4, 16, 16), 90)
    p.arcTo(QRectF(4, 4, 16, 16), 90, 300)
    p.moveTo(12, 1.5)
    p.lineTo(15, 4)
    p.lineTo(12, 6.5)


def _play_pause(p: QPainterPath) -> None:
    p.moveTo(4, 6)
    p.lineTo(12, 12)
    p.lineTo(4, 18)
    p.closeSubpath()
    for x in (15, 19):
        p.moveTo(x, 6)
        p.lineTo(x, 18)


SHAPES: dict[str, Callable[[QPainterPath], None]] = {
    "doomscroll": _phone,
    "watch": _screen,
    "refresh": _refresh,
    "auto_scroll": _auto_scroll,
    "focus": _focus,
    "effects": _sparkle,
    "mic": _mic,
    "mic_off": _mic_off,
    "speed": _speed,
    "previous": _previous,
    "next": _next,
    "back": _back,
    "forward": _forward,
    "play_pause": _play_pause,
}


def pixmap(name: str, color: str, size: int = 18, dpr: float = 1.0) -> QPixmap:
    path = QPainterPath()
    SHAPES[name](path)
    side = max(1, round(size * dpr))
    pm = QPixmap(side, side)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(side / 24.0, side / 24.0)
    pen = QPen(QColor(color), 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.drawPath(path)
    painter.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def icon(name: str, color: str, size: int = 18, dpr: float = 2.0) -> QIcon:
    """A theme-coloured icon. Rendered at ``dpr`` (2 by default) so it stays sharp up to 200 %."""
    return QIcon(pixmap(name, color, size, dpr))


def bounds_ok(name: str) -> bool:
    """Every shape stays inside its 24-unit grid (tested)."""
    path = QPainterPath()
    SHAPES[name](path)
    r = path.boundingRect()
    return (
        r.left() >= 0 and r.top() >= 0 and r.right() <= 24 and r.bottom() <= 24 and not r.isEmpty()
    )


__all__ = ["SHAPES", "bounds_ok", "icon", "pixmap"]
