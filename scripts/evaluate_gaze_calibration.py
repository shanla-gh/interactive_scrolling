"""Gaze calibration accuracy with a real person (Director tool, Brief 009).

Shows a full-screen sequence of targets: 9 calibration points, then 8 *different* evaluation
points (separate samples, never used for fitting), each held for ``--hold-s`` while the face
landmarker samples the webcam (first 0.6 s per point skipped: the eyes are still moving).
Features per sample: iris offsets of both eyes (horizontal, vertical, in eye widths) and head
yaw / pitch / roll (``wellbeing/gaze.py``). Two models are fitted on the calibration samples
only and scored on the evaluation samples:

* ``affine``: screen x, y = linear function of the features (ridge regression);
* ``quadratic``: adds squared iris terms.

Reported: median / p90 pixel error, error as a share of the screen diagonal, 3x3 region
accuracy, tracking availability (share of samples with a usable estimate) and drift (error of
a repeated centre point at the end against the calibration). Only these numbers are saved
(``--json``); no images, landmarks or gaze coordinates.

Usage: python scripts/evaluate_gaze_calibration.py --json reports/b9_gaze_calibration.json
Press Esc to abort.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import cv2
from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QApplication, QWidget

from interactive_scrolling.vision.face_tracker import MediaPipeFaceTracker
from interactive_scrolling.vision.model_assets import FACE_MODEL
from interactive_scrolling.wellbeing import gaze_calibration as gc
from interactive_scrolling.wellbeing.gaze import estimate_gaze

SETTLE_S = gc.SETTLE_S


class Targets(QWidget):
    def __init__(self, points: list[tuple[float, float, str]], hold_s: float) -> None:
        super().__init__()
        self.points = points
        self.hold_s = hold_s
        self.index = -1
        self.started = 0.0
        self.samples: list[tuple[int, list[float] | None]] = []
        self.aborted = False
        self.camera = cv2.VideoCapture(0, cv2.CAP_MSMF)
        self.tracker = MediaPipeFaceTracker(FACE_MODEL.path())
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.setWindowState(Qt.WindowState.WindowFullScreen)

    def start(self) -> None:
        self.showFullScreen()
        self.next_point()
        self.timer.start(15)

    def next_point(self) -> None:
        self.index += 1
        self.started = time.monotonic()
        if self.index >= len(self.points):
            self.timer.stop()
            self.close()
        self.update()

    def tick(self) -> None:
        ok, frame = self.camera.read()
        elapsed = time.monotonic() - self.started
        if ok and elapsed >= SETTLE_S and self.index < len(self.points):
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            face = self.tracker.process(rgb, int(time.monotonic() * 1000))
            estimate = estimate_gaze(face)
            usable = estimate is not None and estimate.usable
            self.samples.append((self.index, gc.features(estimate) if usable else None))
        if elapsed >= self.hold_s:
            self.next_point()

    def keyPressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.key() == Qt.Key.Key_Escape:
            self.aborted = True
            self.timer.stop()
            self.close()

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(17, 18, 20))
        if 0 <= self.index < len(self.points):
            x, y, phase = self.points[self.index]
            centre = QPointF(x * self.width(), y * self.height())
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(76, 195, 138))
            painter.drawEllipse(centre, 14, 14)
            painter.setBrush(QColor(17, 18, 20))
            painter.drawEllipse(centre, 4, 4)
            painter.setPen(QColor(150, 150, 150))
            painter.drawText(
                20, 30, f"{phase}: look at the dot ({self.index + 1}/{len(self.points)})"
            )
        painter.end()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--hold-s", type=float, default=2.0)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    app = QApplication(sys.argv[:1])
    points = [(t.x, t.y, t.phase) for t in gc.targets()]
    widget = Targets(points, args.hold_s)
    began = time.monotonic()
    QTimer.singleShot(0, widget.start)
    app.exec()
    widget.camera.release()
    if widget.aborted:
        print("aborted")
        return 1
    screen = app.primaryScreen().geometry()
    report = gc.evaluate(widget.samples, gc.targets(), screen.width(), screen.height())
    report["duration_s"] = round(time.monotonic() - began, 1)
    print(json.dumps(report, indent=2))
    if args.json:
        args.json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
