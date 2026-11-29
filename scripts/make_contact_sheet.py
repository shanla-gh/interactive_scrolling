"""Compose a labelled contact sheet from rendered screenshots (Brief 010 review aid).

Usage:
    python scripts/make_contact_sheet.py --dir screenshots/brief010/final/main \
        --out screenshots/brief010/final/contact_sheet.png \
        --rows black,white,gray --columns expanded,collapsed,settings_appearance --prefix 01_

Each cell is ``<prefix><row>_<column>.png`` scaled to ``--cell-width``; missing files are left
blank and named in the cell. The sheet is a review aid made of real screenshots only.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--rows", default="black,white,gray")
    parser.add_argument("--columns", default="expanded,collapsed,settings_appearance")
    parser.add_argument("--prefix", default="01_")
    parser.add_argument("--cell-width", type=int, default=760)
    parser.add_argument("--title", default="Interactive Scrolling 0.10.0b1 - themes and layouts")
    args = parser.parse_args()
    _app = QGuiApplication(sys.argv[:1])
    rows = args.rows.split(",")
    columns = args.columns.split(",")
    images: dict[tuple[str, str], QImage | None] = {}
    cell_h = 0
    for row in rows:
        for column in columns:
            path = args.dir / f"{args.prefix}{row}_{column}.png"
            image = QImage(str(path)) if path.exists() else None
            if image is not None and not image.isNull():
                image = image.scaledToWidth(
                    args.cell_width, Qt.TransformationMode.SmoothTransformation
                )
                cell_h = max(cell_h, image.height())
            images[(row, column)] = image
    cell_h = max(cell_h, 200)
    margin, label_h, title_h = 24, 30, 56
    width = margin + len(columns) * (args.cell_width + margin)
    height = title_h + len(rows) * (cell_h + label_h + margin) + margin
    sheet = QImage(width, height, QImage.Format.Format_RGB32)
    sheet.fill(QColor("#2a2c30"))
    painter = QPainter(sheet)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    font = QFont("Segoe UI")
    font.setPixelSize(22)
    font.setBold(True)
    painter.setFont(font)
    painter.setPen(QColor("#f1f2f4"))
    painter.drawText(QRectF(margin, 12, width - 2 * margin, 36), args.title)
    font.setPixelSize(15)
    font.setBold(False)
    painter.setFont(font)
    for r, row in enumerate(rows):
        for c, column in enumerate(columns):
            x = margin + c * (args.cell_width + margin)
            y = title_h + r * (cell_h + label_h + margin)
            painter.setPen(QColor("#c9ccd1"))
            painter.drawText(
                QRectF(x, y, args.cell_width, label_h - 6),
                f"{row.capitalize()} - {column.replace('_', ' ')}",
            )
            image = images[(row, column)]
            if image is None or image.isNull():
                painter.drawText(QRectF(x, y + label_h, args.cell_width, 40), "missing")
                continue
            painter.drawImage(x, y + label_h, image)
    painter.end()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(str(args.out))
    print(f"{args.out} ({width}x{height})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
