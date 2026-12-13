"""Brief 016A (M163): can WebView2 be hosted *inside* a Qt widget, in process?

The Watch Studio player runs in its own WebView2 process and window (Brief 014/015.2). The
supported way to embed WebView2 in another UI framework is Win32 hosting: create a
``CoreWebView2Controller`` with the host window's HWND as parent, on a thread with a Windows
message loop (Qt's main thread has one). This probe checks exactly that, with the WebView2 SDK
pywebview already ships (no new dependency), and a local page (no network, no YouTube).

    python scripts/probe_webview2_hosting_016.py

It shows a small window for a few seconds. Exit code 0: hosted and navigated; 1: failed.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TIMEOUT_S = 30.0


def main() -> int:
    import webview

    lib = Path(webview.__file__).parent / "lib"
    os.add_dll_directory(str(lib / "runtimes" / "win-x64" / "native"))
    os.environ["PATH"] = (
        str(lib / "runtimes" / "win-x64" / "native") + os.pathsep + os.environ["PATH"]
    )
    import clr  # pythonnet (.NET Framework, as pywebview uses it)

    clr.AddReference(str(lib / "Microsoft.Web.WebView2.Core.dll"))
    clr.AddReference("System.Drawing")
    from Microsoft.Web.WebView2.Core import CoreWebView2Environment
    from PySide6.QtWidgets import QApplication, QWidget
    from System import IntPtr
    from System.Drawing import Rectangle

    app = QApplication.instance() or QApplication([])
    host = QWidget()
    host.setWindowTitle("WebView2 hosting probe (Brief 016A)")
    host.resize(480, 300)
    host.show()
    app.processEvents()
    hwnd = int(host.winId())

    def wait(task, what: str):  # type: ignore[no-untyped-def]
        start = time.perf_counter()
        while not task.IsCompleted:
            app.processEvents()  # Qt's loop pumps the Win32 messages WebView2 posts back
            time.sleep(0.005)
            if time.perf_counter() - start > TIMEOUT_S:
                raise TimeoutError(f"{what}: no completion within {TIMEOUT_S} s")
        if task.IsFaulted:
            raise RuntimeError(f"{what}: {task.Exception}")
        return task.Result, time.perf_counter() - start

    data = ROOT / "build" / "webview2_probe"
    data.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    try:
        env, t_env = wait(CoreWebView2Environment.CreateAsync(None, str(data), None), "environment")
        controller, t_ctl = wait(env.CreateCoreWebView2ControllerAsync(IntPtr(hwnd)), "controller")
        controller.Bounds = Rectangle(0, 0, 480, 300)
        controller.IsVisible = True
        done = {"ok": None}

        def on_nav(_sender, args) -> None:  # type: ignore[no-untyped-def]
            done["ok"] = bool(args.IsSuccess)

        controller.CoreWebView2.NavigationCompleted += on_nav
        controller.CoreWebView2.NavigateToString(
            "<html><body style='background:#1e2125;color:#e8eaed;font:20px sans-serif'>"
            "WebView2 hosted in a Qt widget</body></html>"
        )
        start = time.perf_counter()
        while done["ok"] is None and time.perf_counter() - start < TIMEOUT_S:
            app.processEvents()
            time.sleep(0.005)
        # Resizing the Qt widget must be followed by the controller (the host's job).
        host.resize(640, 360)
        app.processEvents()
        controller.Bounds = Rectangle(0, 0, host.width(), host.height())
        version = env.BrowserVersionString
        for _ in range(100):
            app.processEvents()
            time.sleep(0.01)
        controller.Close()
    except Exception as exc:
        print(f"FAILED: {type(exc).__name__}: {exc}")
        return 1
    finally:
        host.close()
    total = time.perf_counter() - t0
    print(
        f"runtime {version}: environment {t_env:.2f} s, controller {t_ctl:.2f} s, "
        f"navigation {'succeeded' if done['ok'] else 'FAILED'}; total {total:.2f} s; "
        f"parent HWND {hwnd:#x} (a Qt widget, main thread)"
    )
    return 0 if done["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
