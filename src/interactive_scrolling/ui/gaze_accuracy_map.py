"""Accuracy map after a gaze accuracy check (Brief 012, CP 80.4).

A scaled picture of the screen: for every check point the target (ring), the estimated gaze
(the mean of that point's estimates, filled dot), a line between them and a circle for the
spread of the single estimates (their uncertainty). The Short's rectangle is outlined when it
was part of the check. Below, the numbers in words: overall, horizontal and vertical error and
their direction, the right vertical third and the right ninth, coverage and jitter.

The point results are kept in memory only for this window; nothing is written.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout, QWidget

TARGET = QColor(76, 195, 138)
ESTIMATE = QColor(240, 160, 60)
MISSING = QColor(229, 83, 75)


class AccuracyCanvas(QWidget):
    def __init__(
        self,
        points: list[dict],
        screen: tuple[int, int],
        video_rect: tuple[float, float, float, float] | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.points = points
        self.screen = screen
        self.video_rect = video_rect
        self.setMinimumSize(480, 270)

    def _frame(self) -> tuple[QRectF, float]:
        w, h = self.screen
        scale = min((self.width() - 20) / w, (self.height() - 20) / h)
        rect = QRectF(
            (self.width() - w * scale) / 2, (self.height() - h * scale) / 2, w * scale, h * scale
        )
        return rect, scale

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect, scale = self._frame()
        painter.fillRect(rect, QColor(24, 26, 29))
        painter.setPen(QPen(QColor(90, 94, 100), 1))
        painter.drawRect(rect)
        for i in (1, 2):  # thirds of the screen
            painter.drawLine(
                QPointF(rect.x(), rect.y() + rect.height() * i / 3),
                QPointF(rect.right(), rect.y() + rect.height() * i / 3),
            )
        if self.video_rect is not None:
            x, y, w, h = self.video_rect
            painter.setPen(QPen(QColor(150, 155, 165), 1, Qt.PenStyle.DashLine))
            painter.drawRect(
                QRectF(rect.x() + x * scale, rect.y() + y * scale, w * scale, h * scale)
            )

        def at(p: list[float] | tuple[float, float]) -> QPointF:
            return QPointF(rect.x() + p[0] * scale, rect.y() + p[1] * scale)

        for item in self.points:
            target = at(item["target"])
            estimate = item.get("estimate")
            if estimate is None:
                painter.setPen(QPen(MISSING, 2))
                painter.drawLine(target + QPointF(-5, -5), target + QPointF(5, 5))
                painter.drawLine(target + QPointF(-5, 5), target + QPointF(5, -5))
                continue
            e = at(estimate)
            spread = float(item.get("spread_px") or 0.0) * scale
            painter.setPen(Qt.PenStyle.NoPen)
            colour = QColor(ESTIMATE)
            colour.setAlpha(50)
            painter.setBrush(colour)
            painter.drawEllipse(e, max(3.0, spread), max(3.0, spread))
            painter.setPen(QPen(QColor(200, 200, 200, 140), 1))
            painter.drawLine(target, e)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(ESTIMATE)
            painter.drawEllipse(e, 4, 4)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(TARGET, 2))
            painter.drawEllipse(target, 6, 6)
        painter.end()


def _direction(dx: float | None, dy: float | None) -> str:
    if dx is None or dy is None:
        return ""
    parts = []
    if abs(dy) >= 30:
        parts.append(f"{abs(dy):.0f} px too {'low' if dy > 0 else 'high'}")
    if abs(dx) >= 30:
        parts.append(f"{abs(dx):.0f} px too far {'right' if dx > 0 else 'left'}")
    return "; on average " + " and ".join(parts) if parts else "; no clear shift"


def summary_text(evaluation: dict) -> str:
    fix = evaluation.get("fixation", {})
    per = evaluation.get("per_sample", {})
    lines = [
        f"Typical error {fix.get('median_px')} px (left-right {fix.get('x_median_abs_px')} px, "
        f"up-down {fix.get('y_median_abs_px')} px)"
        + _direction(fix.get("x_bias_px"), fix.get("y_bias_px"))
        + ".",
        f"Right third of the screen (top / middle / bottom): "
        f"{fix.get('vertical_thirds_accuracy', 0):.0%}; right ninth: "
        f"{fix.get('region_3x3_accuracy', 0):.0%}.",
        f"Tracking available {evaluation.get('tracking_availability', 0):.0%} of the time"
        + (f"; single frames {per['median_px']} px" if per.get("median_px") is not None else "")
        + (
            f"; jitter {evaluation['jitter_px']} px"
            if isinstance(evaluation.get("jitter_px"), int | float)
            else ""
        )
        + ".",
    ]
    grid = evaluation.get("video_grid")
    if grid:
        lines.append(
            f"Inside the Short: right third {grid.get('video_vertical_thirds_accuracy', 0):.0%}, "
            f"right ninth {grid.get('video_region_3x3_accuracy', 0):.0%}."
        )
    drift = evaluation.get("drift_px")
    if drift is not None:
        lines.append(f"Compared with the previous check the average shift changed by {drift} px.")
    return "\n".join(lines)


class AccuracyMapDialog(QDialog):
    def __init__(
        self,
        points: list[dict],
        evaluation: dict,
        screen: tuple[int, int],
        video_rect: tuple[float, float, float, float] | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Gaze accuracy map")
        layout = QVBoxLayout(self)
        legend = QLabel(
            "Ring: where you were asked to look. Dot: where the estimate was (shaded: how much "
            "it varied). Cross: no estimate. Lines: the screen's thirds; dashed: the Short."
        )
        legend.setWordWrap(True)
        layout.addWidget(legend)
        self.canvas = AccuracyCanvas(points, screen, video_rect, self)
        layout.addWidget(self.canvas, 1)
        text = QLabel(summary_text(evaluation))
        text.setWordWrap(True)
        layout.addWidget(text)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        layout.addWidget(close, 0, Qt.AlignmentFlag.AlignRight)
        self.resize(760, 600)


def point_results(
    keys: list[tuple[float, float]], pred: list[tuple[float, float]], grid: set
) -> list[dict]:
    """Per check point: the mean estimate and the spread (RMS distance of single estimates
    from their mean) of its valid estimates."""
    out = []
    for key in dict.fromkeys(keys):
        values = [p for k, p in zip(keys, pred, strict=True) if k == key and not math.isnan(p[0])]
        item: dict = {"target": list(key), "video": tuple(key) in grid}
        if len(values) >= 3:
            mx = sum(v[0] for v in values) / len(values)
            my = sum(v[1] for v in values) / len(values)
            item["estimate"] = [mx, my]
            item["spread_px"] = round(
                math.sqrt(sum((v[0] - mx) ** 2 + (v[1] - my) ** 2 for v in values) / len(values)),
                1,
            )
        out.append(item)
    return out
