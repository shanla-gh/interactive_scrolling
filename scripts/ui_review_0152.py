# ruff: noqa: E501 - usage and report lines
"""Brief 015.2 (M150): render the real windows for the UI 2.0 visual review, and check them.

Renders, in the three themes, at one scale factor and logical window size, with the synthetic
camera (no person) and a stub Watch player (no YouTube content):

* the main window (Doomscroll);
* the Watch workspace;
* Diagnostics open;
* Settings.

It also checks every visible button, check box and label for **clipped text** (the widget
narrower than its text needs) and reports those it finds.
Run once per scale, because Qt reads the scale factor at start:

    $env:QT_SCALE_FACTOR = "1.75"; .venv\\Scripts\\python.exe scripts\\ui_review_0152.py --size 1097x590 --out screenshots\\brief0152\\review
    Remove-Item Env:QT_SCALE_FACTOR
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def clipped(root) -> list[str]:  # type: ignore[no-untyped-def]
    """Visible text widgets whose text is wider than the room they have."""
    from PySide6.QtWidgets import QAbstractButton, QFrame, QLabel

    found = []
    # Squeezed vertically: a visible widget shorter than its minimum (text or content cut).
    for w in (
        root.findChildren(QAbstractButton) + root.findChildren(QLabel) + root.findChildren(QFrame)
    ):
        if not w.isVisible() or w.window() is not root.window():
            continue
        if isinstance(w, QLabel) and w.wordWrap():
            need_h = w.heightForWidth(w.contentsRect().width())
        else:
            need_h = w.minimumSizeHint().height()
        if need_h > 0 and w.height() + 1 < need_h and w.width() > 0:
            name = getattr(w, "text", lambda: "")() or w.objectName() or type(w).__name__
            found.append(
                f"{type(w).__name__} '{str(name)[:40]}' squeezed: needs {need_h}px high, has {w.height()}px"
            )
    for w in root.findChildren(QAbstractButton) + root.findChildren(QLabel):
        if not w.isVisibleTo(root) or not w.isVisible():
            continue
        text = w.text().replace("&", "")
        if not text or (
            isinstance(w, QLabel)
            and (w.wordWrap() or (w.pixmap() is not None and not w.pixmap().isNull()))
        ):
            continue
        if type(w).__name__ in ("ElidedLabel",):
            continue  # elides on purpose and shows the full text as a tooltip
        if isinstance(w, QAbstractButton):
            need, room = w.sizeHint().width(), w.width()  # the hint includes the style's padding
        else:
            need = w.fontMetrics().horizontalAdvance(text.splitlines()[0])
            room = w.contentsRect().width()
        if need > room + 1:
            found.append(f"{type(w).__name__} '{text[:40]}' needs {need}px, has {room}px")
    return found


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--size", default="1366x768", help="logical window size")
    p.add_argument("--out", type=Path, default=ROOT / "screenshots" / "brief0152" / "review")
    args = p.parse_args()
    sys.path.insert(0, str(ROOT))
    from PySide6.QtCore import QEventLoop, QObject, QTimer, Signal
    from PySide6.QtWidgets import QApplication
    from tests.helpers import ScriptedTracker, camera_factory

    from interactive_scrolling.config.settings import AppSettings
    from interactive_scrolling.services import offline_services
    from interactive_scrolling.ui.main_window import MainWindow

    _app = QApplication(sys.argv[:1])

    def wait(ms: int) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    class StubPlayer(QObject):
        changed = Signal(str)
        position = -1.0

        def follow(self, *_a) -> None:
            pass

        def shutdown(self) -> None:
            pass

    w, h = (int(v) for v in args.size.split("x"))
    scale = os.environ.get("QT_SCALE_FACTOR", "1")
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=lambda: ScriptedTracker(),
        services=offline_services(),
    )
    window.watch._factory = StubPlayer
    window.resize(w, h)
    window.show()
    window.start_camera()
    wait(1200)
    for video in ("aqz-KE-bpKQ", "YE7VzlLtp-4"):
        window.watch.add(video)
    args.out.mkdir(parents=True, exist_ok=True)
    tag = f"{w}x{h}@{scale}"
    report: dict[str, list[str]] = {}

    def capture(name: str, widget) -> None:  # type: ignore[no-untyped-def]
        wait(350)
        widget.grab().save(str(args.out / f"{name}_{tag}.png"))
        report[name] = clipped(widget)

    for theme in ("black", "gray", "white"):
        window.set_theme(theme)
        window.workspace_control.select("doomscroll")
        capture(f"main_{theme}", window)
        window.workspace_control.select("watch")
        capture(f"watch_{theme}", window)
        window.workspace_control.select("doomscroll")
        window.console.set_expanded(True)
        capture(f"diagnostics_{theme}", window)
        window.console.set_expanded(False)
        window.settings_window.open_page("camera")
        capture(f"settings_{theme}", window.settings_window)
        window.settings_window.close()
    window.set_theme("black")
    minimum = window.minimumSizeHint()
    summary = {
        "tag": tag,
        "minimum_logical": [minimum.width(), minimum.height()],
        "clipped": {k: v for k, v in report.items() if v},
    }
    (args.out / f"check_{tag}.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    window.watch.shutdown()
    window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
