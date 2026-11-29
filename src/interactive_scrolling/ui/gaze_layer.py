"""Gaze visualization drawn over the live Short (Brief 011, M70-M72).

A separate layer painted by ``PreviewView`` after the video picture: the captured frames are
never changed. It draws, depending on the selected view:

* the local gaze marker - a restrained ring with a cross, dark outline under a light colour so
  it reads on any video, with a faint circle for the estimate's uncertainty;
* a short trail of recent positions that fades with age and is broken (never connected) across
  tracking gaps, gaze outside the video and context changes;
* the heatmap (``gaze/heatmap.py``) as a smooth, semi-transparent colour layer;
* the friend's marker and trail in Doomscroll Together (another colour and marker shape).

Everything here is display state in memory: bounded histories, nothing written to disk.
"""

from __future__ import annotations

import itertools
import time
from collections import deque
from dataclasses import dataclass, field

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

from interactive_scrolling.gaze import heatmap as hm

LOCAL_COLOUR = QColor(92, 214, 150)
REMOTE_COLOUR = QColor(96, 170, 255)
OUTLINE = QColor(10, 12, 14, 200)
TRAIL_MAX = 120
"""At most this many trail points per participant (8 s at 15 per second)."""


@dataclass
class Track:
    """One participant's current point and recent trail (normalized video coordinates)."""

    name: str
    colour: QColor
    point: tuple[float, float] | None = None
    inside: bool = False
    t: float = 0.0
    trail: deque = field(default_factory=lambda: deque(maxlen=TRAIL_MAX))
    """(t, u, v, segment) - a new segment starts after every gap."""
    segment: int = 0
    uncertainty: float | None = None
    """Radius as a share of the video width."""

    def add(self, t: float, u: float | None, v: float | None, inside: bool) -> None:
        if u is None or v is None or not inside:
            if self.point is not None or inside is False:
                self.segment += 1  # a gap or a look outside the video breaks the trail
            self.point = None if u is None else (u, v)  # type: ignore[assignment]
            self.inside = False
            self.t = t
            return
        self.point = (u, v)
        self.inside = True
        self.t = t
        self.trail.append((t, u, v, self.segment))

    def clear(self) -> None:
        self.point = None
        self.inside = False
        self.trail.clear()
        self.segment += 1


@dataclass
class GazeLayer:
    view: str = "off"
    opacity: float = 0.55
    trail_s: float = 1.5
    heatmap_view: str = "mine"
    show_friend: bool = True
    local: Track = field(default_factory=lambda: Track("You", LOCAL_COLOUR))
    remote: Track | None = None
    heat_local: hm.Heatmap = field(default_factory=hm.Heatmap)
    heat_remote: hm.Heatmap = field(default_factory=hm.Heatmap)
    status: str = ""
    """One short line for the video (empty when tracking normally)."""
    paint_ms: deque = field(default_factory=lambda: deque(maxlen=120))
    _image: QImage | None = None
    _image_key: tuple = ()

    @property
    def active(self) -> bool:
        return self.view != "off" or (self.remote is not None and self.show_friend)

    def shows(self, part: str) -> bool:
        view = self.view
        return {
            "point": view in ("point", "trail", "point_heatmap"),
            "trail": view == "trail",
            "heatmap": view in ("heatmap", "point_heatmap"),
        }[part]

    # ------------------------------------------------------------------ heatmap image

    def _grid(self) -> np.ndarray | None:
        if self.heatmap_view == "friend":
            return self.heat_remote.normalized() if self.heat_remote.total_s > 0 else None
        if self.heatmap_view == "combined":
            grid = hm.combined([self.heat_local, self.heat_remote])
            peak = float(grid.max())
            return grid / peak if peak > 0 else None
        return self.heat_local.normalized() if self.heat_local.total_s > 0 else None

    def heat_image(self) -> QImage | None:
        key = (self.heatmap_view, self.heat_local.version, self.heat_remote.version)
        if key == self._image_key:
            return self._image
        self._image_key = key
        grid = self._grid()
        if grid is None:
            self._image = None
            return None
        rows, cols = grid.shape
        rgba = np.zeros((rows, cols, 4), dtype=np.uint8)
        for r in range(rows):
            for c in range(cols):
                rgba[r, c] = hm.colour(float(grid[r, c]))
        image = QImage(rgba.data, cols, rows, cols * 4, QImage.Format.Format_RGBA8888)
        self._image = image.copy()  # own the pixels
        return self._image

    # ------------------------------------------------------------------ painting

    def paint(self, painter: QPainter, rect: QRectF, now: float | None = None) -> None:
        started = time.perf_counter()
        now = time.perf_counter() if now is None else now
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self.shows("heatmap"):
            image = self.heat_image()
            if image is not None:
                painter.setOpacity(self.opacity)
                painter.drawImage(rect, image)
                painter.setOpacity(1.0)
        tracks = [self.local] if self.view != "off" else []
        if self.remote is not None and self.show_friend:
            tracks.append(self.remote)
        for track in tracks:
            if self.shows("trail") or track is self.remote:
                self._paint_trail(painter, rect, track, now)
        for track in tracks:
            if (self.shows("point") or track is self.remote) and track.point and track.inside:
                self._paint_marker(painter, rect, track, square=track is self.remote)
        if self.status and self.view != "off":
            painter.setPen(QColor(241, 242, 244, 220))
            painter.drawText(
                rect.adjusted(10, 0, -10, -10),
                int(Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft),
                self.status,
            )
        painter.restore()
        self.paint_ms.append((time.perf_counter() - started) * 1000)

    def _xy(self, rect: QRectF, u: float, v: float) -> QPointF:
        return QPointF(rect.x() + u * rect.width(), rect.y() + v * rect.height())

    def _paint_trail(self, painter: QPainter, rect: QRectF, track: Track, now: float) -> None:
        points = [p for p in track.trail if now - p[0] <= self.trail_s]
        for a, b in itertools.pairwise(points):
            if a[3] != b[3]:
                continue  # never connect across a gap
            age = (now - b[0]) / max(self.trail_s, 1e-3)
            colour = QColor(track.colour)
            colour.setAlphaF(max(0.0, 0.85 * (1 - age)))
            painter.setPen(QPen(OUTLINE, 5, cap=Qt.PenCapStyle.RoundCap))
            painter.drawLine(self._xy(rect, a[1], a[2]), self._xy(rect, b[1], b[2]))
            painter.setPen(QPen(colour, 2.5, cap=Qt.PenCapStyle.RoundCap))
            painter.drawLine(self._xy(rect, a[1], a[2]), self._xy(rect, b[1], b[2]))

    def _paint_marker(self, painter: QPainter, rect: QRectF, track: Track, square: bool) -> None:
        assert track.point is not None
        centre = self._xy(rect, *track.point)
        if track.uncertainty:
            radius = track.uncertainty * rect.width()
            fill = QColor(track.colour)
            fill.setAlphaF(0.10)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(fill)
            painter.drawEllipse(centre, radius, radius)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        size = 11.0
        for pen in (QPen(OUTLINE, 5), QPen(track.colour, 2.2)):
            painter.setPen(pen)
            if square:
                painter.drawRect(QRectF(centre.x() - size, centre.y() - size, 2 * size, 2 * size))
            else:
                painter.drawEllipse(centre, size, size)
            x, y = centre.x(), centre.y()
            painter.drawLine(QPointF(x - 5, y), QPointF(x + 5, y))
            painter.drawLine(QPointF(x, y - 5), QPointF(x, y + 5))
        painter.setPen(QColor(241, 242, 244))
        painter.drawText(QPointF(centre.x() + size + 4, centre.y() - size), track.name)
