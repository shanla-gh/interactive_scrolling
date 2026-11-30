"""Now playing: the live picture of the YouTube Short the user chose to show in the app.

The picture comes from the browser extension's tab capture (see
``integrations/youtube/preview.py``). It keeps the Short's own shape (no stretching), is
decoded only when a new frame arrived, and is never shown while the browser reports that the
tab left Shorts. Without a preview the widget explains in one sentence how to start one.
"""

from __future__ import annotations

import contextlib
import logging

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from interactive_scrolling.integrations.youtube.preview import PreviewFeed, PreviewStatus
from interactive_scrolling.ui import theme

SHORTS_ASPECT = 9 / 16

HOW_TO = (
    "Watch here while you scroll.\n\nIn your browser, open a YouTube Short, click the "
    "Interactive Scrolling extension icon and choose “Show this Short in the app”."
)
NOT_CONNECTED = (
    "Your browser is not connected.\n\nSet up the Interactive Scrolling extension once "
    "(Settings, Browser), then open YouTube Shorts."
)


class PreviewView(QWidget):
    def __init__(self, feed: PreviewFeed | None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.feed = feed
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(90, 160)
        self.image: QImage | None = None
        self._number: int | None = None
        self.status: PreviewStatus | None = None
        self.browser_connected = False
        self.decoded = 0
        """Frames decoded (each new frame once; repeated paints reuse it)."""
        self.gaze_layer = None
        """Brief 011: the gaze visualization drawn over the picture (``GazeLayer``)."""
        self.gaze_error = ""
        """Set when drawing the gaze layer failed (the layer is then switched off)."""
        self.previous_image: QImage | None = None
        self.next_image: QImage | None = None
        """Brief 015.2 (M142): frames of the Shorts around the current one (``FeedHistory``)."""

    # ------------------------------------------------------------------ state

    def refresh(self) -> bool:
        """Take the newest frame from the feed; returns True when the picture changed."""
        if self.feed is None:
            return False
        frame = self.feed.latest()
        if frame is None:
            if self.image is not None:
                self.image = None
                self._number = None
                self.update()
                return True
            return False
        if frame.number == self._number:
            return False
        image = QImage.fromData(frame.jpeg, "JPG")
        if image.isNull():
            return False
        self.image = image
        self._number = frame.number
        self.decoded += 1
        self.update()
        return True

    def set_status(self, status: PreviewStatus | None, browser_connected: bool) -> None:
        changed = (status is None) != (self.status is None) or (
            status is not None
            and self.status is not None
            and (status.state, status.reason) != (self.status.state, self.status.reason)
        )
        self.status = status
        if browser_connected != self.browser_connected:
            changed = True
        self.browser_connected = browser_connected
        if changed:
            self.update()

    def message(self) -> str:
        """The sentence shown instead of a picture."""
        status = self.status
        if status is not None and status.connected and status.state == "hidden":
            if "not on screen" in status.reason:
                return "The Short is not on screen in your browser tab."
            return (
                "Your browser tab left YouTube Shorts.\n\nThe picture returns when the tab "
                "shows a Short again."
            )
        if status is not None and status.connected:
            return "Waiting for the first picture..."
        if not self.browser_connected:
            return NOT_CONNECTED
        if status is not None and status.reason and status.reason != "waiting for the first frame":
            return f"Preview stopped: {status.reason}.\n\n{HOW_TO}"
        return HOW_TO

    # ------------------------------------------------------------------ painting

    STRIP = 0.08
    """Each preview strip's height as a share of the active Short's height (Brief 015.2)."""

    def set_neighbours(self, previous: QImage | None, following: QImage | None) -> None:
        if previous is self.previous_image and following is self.next_image:
            return
        self.previous_image, self.next_image = previous, following
        self.update()

    def _strips(self) -> tuple[bool, bool]:
        live = self.image is not None
        return live and self.previous_image is not None, live and self.next_image is not None

    def frame_rect(self) -> QRectF:
        """Where the 9:16 picture goes: as large as fits, centred (cinema area, Brief 010);
        with previous / next strips, the Short leaves room for them above and below."""
        top, bottom = self._strips()
        if top or bottom:
            w, h = self.width(), self.height()
            share = 1 + self.STRIP * (int(top) + int(bottom))
            usable = h / share
            if w / max(1.0, usable) > SHORTS_ASPECT:
                pw, ph = usable * SHORTS_ASPECT, usable
            else:
                pw, ph = float(w), w / SHORTS_ASPECT
            gap = ph * self.STRIP
            total = ph + gap * (int(top) + int(bottom))
            y = (h - total) / 2 + (gap if top else 0)
            return QRectF((w - pw) / 2, y, pw, ph)
        w, h = self.width(), self.height()
        if w / max(1, h) > SHORTS_ASPECT:
            pw, ph = h * SHORTS_ASPECT, float(h)
        else:
            pw, ph = float(w), w / SHORTS_ASPECT
        return QRectF((w - pw) / 2, (h - ph) / 2, pw, ph)

    section = staticmethod(lambda name: contextlib.nullcontext())
    """Timing hook (the window sets it to ``StallMonitor.section``)."""

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        with self.section("preview paint"):
            self._paint()

    def _paint_strips(self, painter: QPainter, rect: QRectF) -> None:
        """The bottom of the previous Short above, the top of the next one below (dimmed)."""
        top, bottom = self._strips()
        gap = rect.height() * self.STRIP
        for show, image, y, part in (
            (top, self.previous_image, rect.y() - gap, "bottom"),
            (bottom, self.next_image, rect.bottom() + 4, "top"),
        ):
            if not show or image is None or image.isNull():
                continue
            strip = QRectF(rect.x(), y, rect.width(), gap - 4)
            src_h = image.height() * (strip.height() / rect.height())
            src_y = image.height() - src_h if part == "bottom" else 0.0
            painter.save()
            painter.setClipping(False)
            clip = QPainterPath()
            clip.addRoundedRect(strip, 8, 8)
            painter.setClipPath(clip)
            painter.setOpacity(0.55)
            painter.drawImage(strip, image, QRectF(0, src_y, image.width(), src_h))
            painter.restore()

    def _paint(self) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        rect = self.frame_rect()
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        t = theme.tokens()
        painter.fillPath(path, QColor(t.media_bg if self.image is not None else t.surface_alt))
        if self.image is not None:
            painter.save()
            painter.setClipPath(path)
            img = self.image
            scale = min(rect.width() / img.width(), rect.height() / img.height())
            dw, dh = img.width() * scale, img.height() * scale
            target = QRectF(
                rect.x() + (rect.width() - dw) / 2, rect.y() + (rect.height() - dh) / 2, dw, dh
            )
            painter.drawImage(target, img)
            self._paint_strips(painter, rect)
            layer = self.gaze_layer
            if layer is not None and layer.active:
                try:
                    layer.paint(painter, rect)
                except Exception as exc:  # the Short itself must always draw
                    self.gaze_layer = None
                    self.gaze_error = f"{type(exc).__name__}: {exc}"
                    logging.getLogger(__name__).exception(
                        "Gaze overlay disabled after a drawing error."
                    )
            painter.restore()
        else:
            painter.setPen(QPen(QColor(t.border), 1))
            painter.drawPath(path)
            painter.setPen(QColor(t.text_muted))
            margin = 22 if rect.width() > 160 else 10
            text_rect = rect.adjusted(margin, margin, -margin, -margin)
            flags = int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap)
            # UI 2.0 (review at 175 %): shrink the message until it fits the frame instead of
            # letting its first lines fall outside; the smallest size is clipped to the frame.
            font = painter.font()
            size = font.pointSizeF() if font.pointSizeF() > 0 else 10.0
            while size > 7.0:
                font.setPointSizeF(size)
                painter.setFont(font)
                need = painter.boundingRect(text_rect, flags, self.message())
                if need.height() <= text_rect.height() and need.width() <= text_rect.width():
                    break
                size -= 0.5
            painter.setClipRect(rect)
            painter.drawText(text_rect, flags, self.message())
        painter.end()
