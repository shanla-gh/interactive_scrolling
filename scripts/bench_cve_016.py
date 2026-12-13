
"""Brief 016A (M165): the real pipeline, legacy (before the CVE) vs unified, on identical input.

A replay camera plays the public MediaPipe sample photograph (``tests/.cache/woman_hands.jpg``)
moved along a known path at 30 fps (1280 x 720), through the real ``VisionPipeline`` and the
real MediaPipe hand landmarker. No physical camera is opened (nothing of the room is captured).
``--padded`` repeats every other frame exactly (a camera padding 15 unique fps to 30): the
worst case for the CVE's repeat detector, which then compares whole frames.

Run it against a source tree, so the same script measures both versions:

    python scripts/bench_cve_016.py --src src --json reports/b16a/cve_bench_unified.json
    python scripts/bench_cve_016.py --src <legacy worktree>/src --json ...legacy.json

Only APIs that exist in both versions are used.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--seconds", type=float, default=30.0)
    ap.add_argument("--warmup", type=float, default=4.0)
    ap.add_argument("--padded", action="store_true")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    sys.path.insert(0, str(args.src.resolve()))
    sys.path.insert(1, str(ROOT / "scripts"))

    import cv2

    import interactive_scrolling
    from interactive_scrolling.config.settings import CameraSettings, TrackingSettings
    from interactive_scrolling.core.diagnostics import ResourceMonitor
    from interactive_scrolling.core.pipeline import CameraState, TrackerState, VisionPipeline
    from interactive_scrolling.vision.camera import Frame
    from interactive_scrolling.vision.hand_tracker import MediaPipeHandTracker
    from interactive_scrolling.vision.model_assets import default_model_path

    assert Path(interactive_scrolling.__file__).resolve().is_relative_to(args.src.resolve()), (
        "wrong source tree"
    )
    from tracker_lab_016 import Condition, base_frame, sequence

    base = cv2.cvtColor(base_frame(), cv2.COLOR_RGB2BGR)
    clip = [img for _, img, _ in sequence(Condition("bench", 140.0, 1.0, False, 2.0), base)]

    class ReplayCamera:
        def __init__(self, settings) -> None:  # type: ignore[no-untyped-def]
            self.actual_width, self.actual_height = 1280, 720
            self.n = 0
            self.next_t = 0.0

        def open(self) -> None:
            self.next_t = time.perf_counter()

        def read(self):  # type: ignore[no-untyped-def]
            self.next_t += 1 / 30
            delay = self.next_t - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            k = (self.n // 2) * 2 if args.padded else self.n
            image = clip[k % len(clip)]
            if args.padded and self.n % 2:
                image = self.last  # the same buffer content, copied as a driver would
            self.last = image.copy()
            self.n += 1
            return Frame(image_bgr=self.last, index=self.n - 1, timestamp_ns=time.perf_counter_ns())

        def close(self) -> None:
            pass

    class Collector:
        def __init__(self) -> None:
            self.lock = threading.Lock()
            self.latency: list[float] = []
            self.inference: list[float] = []

        def on_frame(self, frame) -> None:  # type: ignore[no-untyped-def]
            with self.lock:
                self.latency.append(frame.latency_ms)
                if frame.inference_ms is not None:
                    self.inference.append(frame.inference_ms)

        def on_camera_state(self, *a) -> None:  # type: ignore[no-untyped-def]
            pass

        def on_tracker_state(self, *a) -> None:  # type: ignore[no-untyped-def]
            pass

    collector = Collector()
    tracking = TrackingSettings()
    pipeline = VisionPipeline(
        collector,
        camera_factory=ReplayCamera,
        tracker_factory=lambda: MediaPipeHandTracker(tracking, default_model_path()),
    )
    pipeline.launch()
    while pipeline.tracker_state in (TrackerState.NOT_LOADED, TrackerState.LOADING):
        time.sleep(0.01)
    pipeline.start_camera(CameraSettings(width=1280, height=720))
    while pipeline.camera_state is CameraState.STARTING:
        time.sleep(0.005)
    time.sleep(args.warmup)
    with collector.lock:
        collector.latency.clear()
        collector.inference.clear()
    monitor = ResourceMonitor()
    monitor.sample()
    start = pipeline.metrics()
    cpu, rss = [], []
    t0 = time.perf_counter()
    while time.perf_counter() - t0 < args.seconds:
        time.sleep(1.0)
        r = monitor.sample()
        cpu.append(r.cpu_percent_of_machine)
        rss.append(r.rss_mb)
    end = pipeline.metrics()
    elapsed = time.perf_counter() - t0
    pipeline.shutdown()

    def pct(values: list[float], q: float) -> float:
        s = sorted(values)
        return round(s[min(len(s) - 1, int(q / 100 * len(s)))], 2)

    result = {
        "version": getattr(interactive_scrolling, "__version__", "?"),
        "padded": args.padded,
        "seconds": round(elapsed, 1),
        "processed_fps": round((end.frames_processed - start.frames_processed) / elapsed, 2),
        "captured_fps": round((end.frames_captured - start.frames_captured) / elapsed, 2),
        "dropped": end.frames_dropped - start.frames_dropped,
        "latency_ms": {q: pct(collector.latency, q) for q in (50, 95, 99)},
        "inference_ms": {q: pct(collector.inference, q) for q in (50, 95, 99)},
        "cpu_percent_machine_mean": round(sum(cpu) / len(cpu), 1),
        "rss_mb_max": round(max(rss), 1),
    }
    print(json.dumps(result))
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
