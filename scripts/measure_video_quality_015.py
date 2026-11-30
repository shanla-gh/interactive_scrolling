# ruff: noqa: E501 - measurement tool
"""Brief 015 (M118): where does the in-app Shorts preview lose picture quality?

Real chain, this computer: the application (synthetic camera scene) with the real bridge, a
throw-away signed-out Edge profile with the real extension, real YouTube Shorts, the real tab
capture. Per run it records:

* the source: the YouTube ``<video>``'s intrinsic size (``videoWidth`` x ``videoHeight``) and
  ``getVideoPlaybackQuality()`` (decoded / dropped frames);
* the page: viewport size and ``devicePixelRatio``, the Short's rectangle (CSS pixels) and so
  the device pixels the browser itself paints the Short with;
* the transport: the JPEG frames the app receives (pixel size, bytes, rate, transport delay);
* the display: the app preview's painted rectangle in device pixels (how much the received
  picture is scaled up or down);
* sharpness: variance of the Laplacian of (a) the browser's own rendering of the Short region
  (DevTools screenshot, the reference) and (b) the app's received frame, both resampled to the
  app's displayed size. Same content, same instant (within one frame), same metric.

Screenshots contain YouTube content: they are written only to ``--out`` (git-ignored).

Usage: python scripts/measure_video_quality_015.py --out screenshots/brief015/quality
           [--profile NAME] [--seconds 8] [--json out.json]
"""

from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path

_sys.path.insert(0, str(_Path(__file__).resolve().parent))
import argparse
import base64
import json
import os
import socket
import statistics
import sys
import time
from pathlib import Path

from _tempdir import scratch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--profile", default=None, help="preview quality profile (app setting)")
    parser.add_argument("--size", default="1536x824")
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--seconds", type=float, default=8.0)
    parser.add_argument("--json", type=Path)
    parser.add_argument(
        "--paused",
        action="store_true",
        help="Brief 015.2: pause the Short and compare the app's frame with the browser's own "
        "device-resolution picture of the same frame (SSIM, PSNR)",
    )
    return parser.parse_args()


ARGS = parse()
os.environ["QT_SCALE_FACTOR"] = str(ARGS.scale)

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from tests.browser_helpers import TAB_CAPTURE_TEST_ARGS, Browser, find_browser  # noqa: E402

from interactive_scrolling.config.settings import AppSettings, CameraSettings  # noqa: E402
from interactive_scrolling.services import build_services  # noqa: E402
from interactive_scrolling.ui.theme import apply_theme  # noqa: E402
from synthetic_scene import H, SceneCamera, ScriptedHand, W  # noqa: E402

PAGE_METRICS = """(() => {
  const v = [...document.querySelectorAll('video')].find(x => {
    const r = x.getBoundingClientRect(); return r.width > 50 && r.height > 50 && r.top < innerHeight && r.bottom > 0;
  });
  if (!v) return JSON.stringify({error: 'no visible video'});
  const r = v.getBoundingClientRect();
  const q = v.getVideoPlaybackQuality ? v.getVideoPlaybackQuality() : {};
  return JSON.stringify({dpr: devicePixelRatio, vw: innerWidth, vh: innerHeight,
    rect: [r.x, r.y, r.width, r.height], source: [v.videoWidth, v.videoHeight],
    decoded: q.totalVideoFrames, dropped: q.droppedVideoFrames, t: v.currentTime});
})()"""


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def pump(app: QApplication, seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)


def sharpness(img: np.ndarray, size: tuple[int, int]) -> float:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    gray = cv2.resize(gray, size, interpolation=cv2.INTER_AREA)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def ssim(a: np.ndarray, b: np.ndarray) -> float:
    """Mean structural similarity of two grayscale images (Gaussian window 11, sigma 1.5)."""
    a, b = a.astype(np.float64), b.astype(np.float64)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    blur = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5)  # noqa: E731
    mu_a, mu_b = blur(a), blur(b)
    var_a = blur(a * a) - mu_a**2
    var_b = blur(b * b) - mu_b**2
    cov = blur(a * b) - mu_a * mu_b
    num = (2 * mu_a * mu_b + c1) * (2 * cov + c2)
    den = (mu_a**2 + mu_b**2 + c1) * (var_a + var_b + c2)
    return float((num / den)[8:-8, 8:-8].mean())


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    mse = float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))
    return 99.0 if mse == 0 else 10 * np.log10(255**2 / mse)


def compare(ref: np.ndarray, got: np.ndarray, size: tuple[int, int]) -> dict:
    """Both pictures at ``size`` (reference downscaled with area averaging, the app frame
    scaled with bicubic like the app's smooth scaling), best alignment within +-3 px."""
    r = cv2.cvtColor(cv2.resize(ref, size, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    g = cv2.cvtColor(cv2.resize(got, size, interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2GRAY)
    best = (-1.0, 0, 0)
    m = 3
    for dx in range(-m, m + 1):
        for dy in range(-m, m + 1):
            a = r[m + dy : r.shape[0] - m + dy, m + dx : r.shape[1] - m + dx]
            b = g[m : g.shape[0] - m, m : g.shape[1] - m]
            score = ssim(a, b)
            if score > best[0]:
                best = (score, dx, dy)
    score, dx, dy = best
    a = r[m + dy : r.shape[0] - m + dy, m + dx : r.shape[1] - m + dx]
    b = g[m : g.shape[0] - m, m : g.shape[1] - m]
    return {
        "size": list(size),
        "ssim": round(score, 4),
        "psnr_db": round(psnr(a, b), 2),
        "shift": [dx, dy],
    }


def main() -> int:
    from interactive_scrolling.ui.main_window import MainWindow

    executable = find_browser(prefer_extension_support=True)
    if executable is None:
        print("Microsoft Edge not installed")
        return 2
    ARGS.out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv)
    apply_theme(app)
    services = build_services(scratch("is-quality-"), start_bridge=False)
    if ARGS.profile:
        from dataclasses import replace

        services.update_settings(
            appearance=replace(services.user_settings.appearance, preview_quality=ARGS.profile)
        )
    bridge = services.bridge
    bridge.port = free_port()
    assert bridge.start()
    token = services.user_settings.pairing_token
    window = MainWindow(
        AppSettings(camera=CameraSettings(width=W, height=H)),
        camera_factory=SceneCamera,
        tracker_factory=ScriptedHand,
        services=services,
    )
    width, height = (int(v) for v in ARGS.size.split("x"))
    window.resize(width, height)
    window.move(0, 0)
    window.show()
    window.start_camera()
    report: dict = {"profile": ARGS.profile or "(app default)"}
    browser = Browser(
        executable, free_port(), extension=True, headless=False, extra_args=TAB_CAPTURE_TEST_ARGS
    )
    try:
        worker = browser.extension_worker()
        worker.eval(
            f"chrome.storage.local.set({{token: '{token}', port: {bridge.port}}})"
            ".then(() => connect())"
        )
        page = browser.new_tab()
        page.call("Page.navigate", url="https://www.youtube.com/shorts")
        pump(app, 5)
        if "consent." in page.eval("location.host"):
            page.eval(
                "[...document.querySelectorAll('button')]"
                ".find(b => b.innerText.trim() === 'Reject all').click()"
            )
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            browser.activate(page)
            if services.controller.status().ready:
                break
            pump(app, 0.5)
        tab_id = bridge.clients()[0].context.shorts.tab_id
        browser.activate(page)
        pump(app, 3.0)  # let the player settle on its adaptive quality
        for _attempt in range(5):  # the tab may not be on a Short yet (harness timing)
            report["start"] = worker.eval(f"startPreview({tab_id})")
            if isinstance(report["start"], dict) and report["start"].get("ok"):
                break
            browser.activate(page)
            pump(app, 2.0)
        pump(app, 4.0)
        window.raise_()
        window.activateWindow()
        services.controller.app_in_front = True
        pump(app, 2.0)
        sizes, byte_counts = [], []
        t_end = time.monotonic() + ARGS.seconds
        while time.monotonic() < t_end:
            frame = bridge.preview.latest()
            if frame is not None:
                img = cv2.imdecode(np.frombuffer(frame.jpeg, np.uint8), cv2.IMREAD_COLOR)
                if img is not None:
                    sizes.append((img.shape[1], img.shape[0]))
                    byte_counts.append(len(frame.jpeg))
            pump(app, 0.1)
        metrics = json.loads(page.eval(PAGE_METRICS))
        status = bridge.preview.status()
        report["page"] = metrics
        if "rect" in metrics:
            dpr = metrics["dpr"]
            _x, _y, w, h = metrics["rect"]
            report["browser_paints_short_px"] = [round(w * dpr), round(h * dpr)]
        report["received_px"] = list(statistics.mode(sizes)) if sizes else None
        report["jpeg_kb_median"] = (
            round(statistics.median(byte_counts) / 1024, 1) if byte_counts else None
        )
        report["received_fps"] = round(status.fps, 1)
        report["transport_ms_median"] = status.transport_ms
        view = window.preview
        rect = view.frame_rect()
        dpr_app = view.devicePixelRatioF()
        report["app_displays_px"] = [round(rect.width() * dpr_app), round(rect.height() * dpr_app)]
        if report["received_px"]:
            report["upscale_factor"] = round(
                report["app_displays_px"][1] / report["received_px"][1], 2
            )
        # Same-instant comparison of sharpness at the app's displayed size.
        frame = bridge.preview.latest()
        shot = page.call(
            "Page.captureScreenshot",
            format="png",
            clip={
                "x": metrics["rect"][0],
                "y": metrics["rect"][1],
                "width": metrics["rect"][2],
                "height": metrics["rect"][3],
                "scale": 1,
            },
            captureBeyondViewport=False,
        )
        ref = cv2.imdecode(
            np.frombuffer(base64.b64decode(shot["data"]), np.uint8), cv2.IMREAD_COLOR
        )
        got = cv2.imdecode(np.frombuffer(frame.jpeg, np.uint8), cv2.IMREAD_COLOR) if frame else None
        disp = (max(2, report["app_displays_px"][0]), max(2, report["app_displays_px"][1]))
        if ref is not None and got is not None:
            report["sharpness_browser"] = round(sharpness(ref, disp), 1)
            report["sharpness_app_frame"] = round(sharpness(got, disp), 1)
            report["sharpness_ratio"] = round(
                report["sharpness_app_frame"] / max(report["sharpness_browser"], 1e-6), 3
            )
            tag = (ARGS.profile or "default").replace(" ", "_")
            cv2.imwrite(
                str(ARGS.out / f"browser_reference_{tag}.png"),
                cv2.resize(ref, disp, interpolation=cv2.INTER_AREA),
            )
            cv2.imwrite(
                str(ARGS.out / f"app_received_{tag}.png"),
                cv2.resize(got, disp, interpolation=cv2.INTER_CUBIC),
            )
        if ARGS.paused:
            # Same content in both pictures: the Short is paused, so the browser shows one frame
            # and the tab capture keeps sending it. The reference is the browser's own picture at
            # device resolution (what the user sees in the browser).
            frames_before = bridge.preview.status().frames
            pause_at = time.monotonic()
            page.eval("document.querySelectorAll('video').forEach(v => v.pause())")
            pump(app, 2.5)
            st = bridge.preview.status()
            report["paused_frames_received"] = st.frames - frames_before
            report["paused_frame_age_s"] = st.frame_age_s
            report["paused_seconds_since_pause"] = round(time.monotonic() - pause_at, 2)
            # The app's frame first: Page.captureScreenshot re-renders the page at its own scale
            # for a moment, and the tab capture can pick up such a frame (measured: magnified,
            # top-left anchored frames when the frame was taken after the screenshot).
            frame = bridge.preview.latest()
            m2 = json.loads(page.eval(PAGE_METRICS))
            x, y, w, h = m2["rect"]
            shot = page.call(
                "Page.captureScreenshot",
                format="png",
                clip={"x": x, "y": y, "width": w, "height": h, "scale": m2["dpr"]},
                captureBeyondViewport=False,
            )
            ref = cv2.imdecode(
                np.frombuffer(base64.b64decode(shot["data"]), np.uint8), cv2.IMREAD_COLOR
            )
            got = (
                cv2.imdecode(np.frombuffer(frame.jpeg, np.uint8), cv2.IMREAD_COLOR)
                if frame
                else None
            )
            if ref is not None and got is not None:
                report["paused_reference_px"] = [ref.shape[1], ref.shape[0]]
                report["paused_received_px"] = [got.shape[1], got.shape[0]]
                report["paused_at_app_display"] = compare(ref, got, disp)
                report["paused_at_browser_size"] = compare(ref, got, (ref.shape[1], ref.shape[0]))
                tag = (ARGS.profile or "default").replace(" ", "_") + (
                    f"_{ARGS.json.stem}" if ARGS.json else ""
                )
                # A third, independent reference: the decoded frame itself (canvas from the paused
                # video element), placed into the element box the way CSS object-fit places it.
                src = page.eval(
                    "(() => { const v = [...document.querySelectorAll('video')].find(x => { const r = x.getBoundingClientRect();"
                    " return r.width > 50 && r.height > 50 && r.top < innerHeight && r.bottom > 0; });"
                    " const c = document.createElement('canvas'); c.width = v.videoWidth; c.height = v.videoHeight;"
                    " c.getContext('2d').drawImage(v, 0, 0);"
                    " return JSON.stringify({fit: getComputedStyle(v).objectFit, url: c.toDataURL('image/png')}); })()"
                )
                info = json.loads(src)
                report["object_fit"] = info["fit"]
                frame_src = cv2.imdecode(
                    np.frombuffer(base64.b64decode(info["url"].split(",", 1)[1]), np.uint8),
                    cv2.IMREAD_COLOR,
                )
                if frame_src is not None:
                    report["decoded_vs_browser"] = compare(frame_src, ref, disp)
                    report["decoded_vs_app"] = compare(frame_src, got, disp)
                cv2.imwrite(str(ARGS.out / f"paused_reference_{tag}.png"), ref)
                cv2.imwrite(str(ARGS.out / f"paused_received_{tag}.png"), got)
        for target in browser.targets():
            if target["url"].endswith("preview.html"):
                from tests.browser_helpers import Session

                doc = Session(target["webSocketDebuggerUrl"], target["id"])
                try:
                    report["extension_last_frame"] = doc.eval(
                        "JSON.stringify(globalThis.__lastFrame || null)"
                    )
                finally:
                    doc.close()
                window.grab().save(str(ARGS.out / f"app_window_{(ARGS.profile or 'default')}.png"))
        window.stop_preview()
        pump(app, 1.0)
    finally:
        browser.close()
        window.close()
        pump(app, 0.5)
    text = json.dumps(report, indent=1, default=str)
    print(text)
    if ARGS.json:
        ARGS.json.parent.mkdir(parents=True, exist_ok=True)
        ARGS.json.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
