# ruff: noqa: E501 - usage and report lines
"""Brief 015 (M134, CP 134.10): render the real windows for a visual review.

Captures the main window (Studio), Settings and the main window with diagnostics open, in the
three themes, at a given scale factor and logical window size, with the synthetic test camera
(no person). Run once per scale, because Qt reads the scale factor at start:

    $env:QT_SCALE_FACTOR = "1.5"; .venv\\Scripts\\python.exe scripts\\ui_review_015.py --size 1280x720 --out screenshots\\brief015\\review
    Remove-Item Env:QT_SCALE_FACTOR

The images are the review's evidence; the defects found are listed in UI_DESIGN_SYSTEM_015.md.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--size", default="1366x768", help="logical window size")
    p.add_argument("--out", type=Path, default=ROOT / "screenshots" / "brief015" / "review")
    args = p.parse_args()
    sys.path.insert(0, str(ROOT))
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication
    from tests.helpers import ScriptedTracker, camera_factory

    from interactive_scrolling.config.settings import AppSettings
    from interactive_scrolling.services import offline_services
    from interactive_scrolling.ui.main_window import MainWindow

    _app = QApplication(sys.argv[:1])  # must exist for the widgets

    def wait(ms: int) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    w, h = (int(v) for v in args.size.split("x"))
    scale = os.environ.get("QT_SCALE_FACTOR", "1")
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=lambda: ScriptedTracker(),
        services=offline_services(),
    )
    window.resize(w, h)
    window.show()
    window.start_camera()
    wait(1200)
    args.out.mkdir(parents=True, exist_ok=True)
    tag = f"{w}x{h}@{scale}"
    for theme in ("black", "gray", "white"):
        window.set_theme(theme)
        wait(400)
        window.grab().save(str(args.out / f"main_{theme}_{tag}.png"))
        window.settings_window.open_page("camera")
        wait(300)
        window.settings_window.grab().save(str(args.out / f"settings_{theme}_{tag}.png"))
        window.settings_window.close()
    window.set_theme("black")
    minimum = window.minimumSizeHint()
    print(f"{tag}: window minimum size hint {minimum.width()}x{minimum.height()} (logical)")
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
