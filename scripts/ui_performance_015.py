# ruff: noqa: E501 - report lines
"""Brief 015 (M134, CP 134.11): time the UI operations of the real window.

The synthetic test camera feeds the pipeline (no person, no model), so the numbers are the
UI's own cost on this computer: window construction and first paint, theme switches,
Diagnostics open and close, the first Settings open, the Settings search, resizing, and the
camera frames processed meanwhile. Each operation is timed until the event queue is idle.

    .venv\\Scripts\\python.exe scripts\\ui_performance_015.py --json reports\\b15\\ui_performance.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--json", type=Path)
    p.add_argument("--repeat", type=int, default=5)
    args = p.parse_args()
    sys.path.insert(0, str(ROOT))
    t_import = time.perf_counter()
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication
    from tests.helpers import ScriptedTracker, camera_factory

    from interactive_scrolling.config.settings import AppSettings
    from interactive_scrolling.services import offline_services
    from interactive_scrolling.ui.main_window import MainWindow

    imports_ms = (time.perf_counter() - t_import) * 1000
    app = QApplication(sys.argv[:1])

    def settle() -> None:
        app.processEvents()
        app.processEvents()

    def wait(ms: int) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def timed(fn) -> float:  # type: ignore[no-untyped-def]
        t0 = time.perf_counter()
        fn()
        settle()
        return (time.perf_counter() - t0) * 1000

    report: dict = {"imports_ms": round(imports_ms)}
    t0 = time.perf_counter()
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=lambda: ScriptedTracker(),
        services=offline_services(),
    )
    report["construct_ms"] = round((time.perf_counter() - t0) * 1000)
    window.resize(1366, 768)
    report["first_show_ms"] = round(timed(window.show))
    window.start_camera()
    wait(1500)
    results: dict[str, list[float]] = {
        "theme_switch": [],
        "diagnostics_open": [],
        "diagnostics_close": [],
        "resize": [],
        "settings_search": [],
    }
    frames_before = window.pipeline.metrics().frames_processed
    stalls_before = len(window.stall_monitor.stalls)
    t_ops = time.perf_counter()
    for i in range(args.repeat):
        for theme in ("gray", "white", "black"):
            results["theme_switch"].append(timed(lambda t=theme: window.set_theme(t)))
        results["diagnostics_open"].append(timed(lambda: window.console.set_expanded(True)))
        results["diagnostics_close"].append(timed(lambda: window.console.set_expanded(False)))
        for size in ((1920, 1050), (1024, 700), (1366, 768)):
            results["resize"].append(timed(lambda s=size: window.resize(*s)))
        if i == 0:
            report["settings_first_open_ms"] = round(
                timed(lambda: window.settings_window.open_page("camera"))
            )
        results["settings_search"].append(
            timed(lambda: window.settings_window.search.setText("camera"))
        )
        window.settings_window.search.clear()
        wait(100)
    ops_s = time.perf_counter() - t_ops
    for key, values in results.items():
        report[key] = {
            "median_ms": round(statistics.median(values), 1),
            "max_ms": round(max(values), 1),
            "n": len(values),
        }
    stalls = list(window.stall_monitor.stalls)[stalls_before:]
    report["ui_stalls_during_ops"] = [s.summary() for s in stalls]
    report["camera_frames_per_s_during_ops"] = round(
        (window.pipeline.metrics().frames_processed - frames_before) / ops_s, 1
    )
    report["camera_frames_per_s_idle"] = round(window.pipeline.metrics().processing_fps, 1)
    window.close()
    text = json.dumps(report, indent=1)
    print(text)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
