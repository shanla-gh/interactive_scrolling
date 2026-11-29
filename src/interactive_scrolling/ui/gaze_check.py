"""Gaze accuracy check (Brief 010, Settings -> Eye tracking).

A full-screen sequence of 18 targets (9 calibration, 8 separate evaluation points, the centre
again), about 2 seconds each, sampled from the application's own face-landmark worker (the
camera is already open in the app). The result is computed by
``wellbeing/gaze_calibration.py``: models are fitted on calibration samples only and scored on
the evaluation samples only. Nothing is stored except the aggregate numbers; no images,
landmarks or gaze coordinates.

This measures the passive estimate for one person in one session. It never moves the cursor,
clicks or controls anything.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from PySide6.QtCore import QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QWidget

from interactive_scrolling.wellbeing import gaze_calibration as gc

HOLD_S = 2.0

FeatureSource = Callable[[], tuple[int, list[float] | None] | None]
"""Returns (face result timestamp in ns, features or None if no usable estimate), or None
before the first face result."""


class GazeCheckWindow(QWidget):
    finished = Signal(object)
    """The report dict (``gaze_calibration.evaluate``), or None when aborted."""

    def __init__(
        self,
        source: FeatureSource,
        hold_s: float = HOLD_S,
        clock: Callable[[], float] = time.monotonic,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setWindowTitle("Gaze accuracy check")
        self.source = source
        self.hold_s = hold_s
        self.clock = clock
        self.points = gc.targets()
        self.index = -1
        self.started = 0.0
        self.began = 0.0
        self.samples: list[tuple[int, list[float] | None]] = []
        self._last_ts: int | None = None
        self.timer = QTimer(self)
        self.timer.setInterval(15)
        self.timer.timeout.connect(self.tick)
        self.setCursor(Qt.CursorShape.BlankCursor)

    def start(self) -> None:
        self.showFullScreen()
        self.began = self.clock()
        self.next_point()
        self.timer.start()

    def next_point(self) -> None:
        self.index += 1
        self.started = self.clock()
        if self.index >= len(self.points):
            self.finish(aborted=False)
            return
        self.update()

    def tick(self) -> None:
        if self.index >= len(self.points):
            return
        elapsed = self.clock() - self.started
        sample = self.source()
        if sample is not None and elapsed >= gc.SETTLE_S:
            timestamp, features = sample
            if timestamp != self._last_ts:  # each face result once
                self._last_ts = timestamp
                self.samples.append((self.index, features))
        if elapsed >= self.hold_s:
            self.next_point()

    def finish(self, aborted: bool) -> None:
        self.timer.stop()
        report = None
        if not aborted:
            size = self.size()
            report = gc.evaluate(self.samples, self.points, size.width(), size.height())
            report["duration_s"] = round(self.clock() - self.began, 1)
            report["hold_s"] = self.hold_s
        self.close()
        self.finished.emit(report)

    def keyPressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.key() == Qt.Key.Key_Escape:
            self.finish(aborted=True)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(17, 18, 20))
        if 0 <= self.index < len(self.points):
            target = self.points[self.index]
            centre = QPointF(target.x * self.width(), target.y * self.height())
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(76, 195, 138))
            painter.drawEllipse(centre, 14, 14)
            painter.setBrush(QColor(17, 18, 20))
            painter.drawEllipse(centre, 4, 4)
            font = QFont()
            font.setPointSizeF(11)
            painter.setFont(font)
            painter.setPen(QColor(160, 164, 170))
            painter.drawText(
                24,
                36,
                f"Look at the dot and keep your head still ({self.index + 1} of "
                f"{len(self.points)}). Esc cancels.",
            )
        painter.end()
