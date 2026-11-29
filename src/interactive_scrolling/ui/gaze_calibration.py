"""Gaze calibration and accuracy check windows (Brief 011/012, Settings -> Eye tracking).

One full-screen target runner for both:

* **Calibrate** (Calibration 2.0, about 26 s): a 2 s lead-in with the instruction alone,
  then 13 dots in a shuffled order, 1.6 s each (the first 0.6 s skipped while the eyes
  settle), then a head-sweep step - keep looking at the centre dot while slowly moving the
  head. During the dots only a small counter is shown, in a screen corner, so reading never
  competes with a dot (Brief 012: the instruction line drew the eyes during the first dot).
* **Accuracy check** (about 30 s): 8 *different* screen points and, when the Short is
  visible, a 3 x 3 grid inside it, in a shuffled order. These samples only score the
  calibration; they are never used to fit it.

Samples come from the application's own face-landmark worker (the camera is already open).
The runner emits the collected samples; nothing is written by it. It never moves the cursor
or controls anything; Esc cancels.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QWidget

from interactive_scrolling.gaze import calibration as cal
from interactive_scrolling.gaze.features import GazeFeatures

SWEEP_S = 3.0
SWEEP_GROUP = 9

Source = Callable[[], tuple[int, GazeFeatures | None] | None]
"""(face result timestamp in ns, features or None) of the newest face result, or None."""


class TargetWindow(QWidget):
    finished = Signal(object)
    """List of ``calibration.Sample`` (points in this screen's logical pixels), or None when
    cancelled."""

    def __init__(
        self,
        source: Source,
        points: list[tuple[float, float]],
        title: str,
        sweep: bool = False,
        hold_s: float = cal.HOLD_S,
        clock: Callable[[], float] = time.monotonic,
        parent: QWidget | None = None,
        lead_in_s: float = cal.LEAD_IN_S,
        sweep_group: int | None = None,
    ) -> None:
        super().__init__(parent, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setWindowTitle(title)
        self.source = source
        self.points = list(points)
        """Target positions in this window's logical pixels."""
        self.title = title
        self.sweep = sweep
        self.hold_s = hold_s
        self.clock = clock
        self.lead_in_s = lead_in_s
        self.sweep_group = SWEEP_GROUP if sweep_group is None else sweep_group
        self.index = -1
        self.started = 0.0
        self.samples: list[cal.Sample] = []
        self._last_ts: int | None = None
        self.timer = QTimer(self)
        self.timer.setInterval(15)
        self.timer.timeout.connect(self.tick)
        self.setCursor(Qt.CursorShape.BlankCursor)

    @property
    def steps(self) -> int:
        return len(self.points) + (1 if self.sweep else 0)

    def start(self, full_screen: bool = True) -> None:
        if full_screen:
            self.showFullScreen()
        else:
            self.show()
        self.started = self.clock()
        if self.lead_in_s <= 0:
            self.next_point()
        self.timer.start()

    def in_sweep(self) -> bool:
        return self.sweep and self.index == len(self.points)

    def target(self) -> tuple[float, float]:
        if self.in_sweep():
            return (self.width() / 2, self.height() / 2)
        return self.points[self.index]

    def next_point(self) -> None:
        self.index += 1
        self.started = self.clock()
        if self.index >= self.steps:
            self.finish(cancelled=False)
            return
        self.update()

    def tick(self) -> None:
        if self.index < 0:
            if self.clock() - self.started >= self.lead_in_s:
                self.next_point()
            else:
                self.update()
            return
        if self.index >= self.steps:
            return
        elapsed = self.clock() - self.started
        duration = SWEEP_S if self.in_sweep() else self.hold_s
        sample = self.source()
        if sample is not None and elapsed >= cal.SETTLE_S:
            timestamp, features = sample
            if timestamp != self._last_ts:  # each face result once
                self._last_ts = timestamp
                group = self.sweep_group if self.in_sweep() else self.index
                self.samples.append(cal.Sample(group, self.target(), features))
        if elapsed >= duration:
            self.next_point()
        else:
            self.update()

    def finish(self, cancelled: bool) -> None:
        self.timer.stop()
        self.close()
        self.finished.emit(None if cancelled else self.samples)

    def keyPressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.key() == Qt.Key.Key_Escape:
            self.finish(cancelled=True)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(17, 18, 20))
        if self.index < 0:
            font = QFont()
            font.setPointSizeF(15)
            painter.setFont(font)
            painter.setPen(QColor(220, 222, 226))
            text = (
                f"{self.title}: look at each dot until its ring closes. Keep your head still "
                "and move only your eyes. Esc cancels."
            )
            area = QRectF(self.width() * 0.2, self.height() * 0.42, self.width() * 0.6, 120)
            painter.drawText(
                area, int(Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap), text
            )
        if 0 <= self.index < self.steps:
            x, y = self.target()
            centre = QPointF(x, y)
            duration = SWEEP_S if self.in_sweep() else self.hold_s
            progress = min(1.0, (self.clock() - self.started) / duration)
            # A ring that closes around the dot: where to look and how long is left.
            painter.setPen(QPen(QColor(76, 195, 138), 3))
            radius = 26 - 14 * progress
            painter.drawEllipse(centre, radius, radius)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(241, 242, 244))
            painter.drawEllipse(centre, 5, 5)
            font = QFont()
            font.setPointSizeF(12)
            painter.setFont(font)
            painter.setPen(QColor(200, 204, 209))
            if self.in_sweep():
                # The sweep instruction is needed while it runs; it sits under the centre dot.
                text = (
                    "Keep looking at the dot and slowly move your head: left and right, up and "
                    "down, a little nearer and further."
                )
                area = QRectF(self.width() * 0.2, y + 40, self.width() * 0.6, 60)
                painter.drawText(
                    area, int(Qt.AlignmentFlag.AlignHCenter | Qt.TextFlag.TextWordWrap), text
                )
            else:
                # Only a small counter in the bottom-left corner, away from every dot.
                text = f"{self.index + 1} / {len(self.points)}   Esc cancels"
                area = QRectF(16, self.height() - 52, 260, 24)
                painter.drawText(area, int(Qt.AlignmentFlag.AlignLeft), text)
            bar = QRectF(30, self.height() - 22, self.width() - 60, 4)
            painter.fillRect(bar, QColor(48, 51, 56))
            done = (self.index + progress) / self.steps
            painter.fillRect(QRectF(bar.x(), bar.y(), bar.width() * done, 4), QColor(76, 195, 138))
        painter.end()


def calibration_points(
    width: int, height: int, rng: random.Random | None = None
) -> list[tuple[float, float]]:
    """Calibration 2.0 dots (13) in a shuffled order."""
    points = [(u * width, v * height) for u, v in cal.CALIBRATION_POINTS_2]
    (rng or random.Random()).shuffle(points)
    return points


def accuracy_points(
    width: int,
    height: int,
    video_rect: tuple[float, float, float, float] | None,
    rng: random.Random | None = None,
) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    """Shuffled evaluation points (screen points and the video grid together), and the video
    grid points (scored separately for the video-region accuracy)."""
    points = [(u * width, v * height) for u, v in cal.ACCURACY_POINTS]
    avoid = tuple((u * width, v * height) for u, v in cal.CALIBRATION_POINTS_2)
    grid = list(cal.video_grid(video_rect, avoid)) if video_rect is not None else []
    allpoints = points + grid
    (rng or random.Random()).shuffle(allpoints)
    return allpoints, grid
