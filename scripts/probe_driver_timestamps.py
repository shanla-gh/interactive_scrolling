"""Driver frame-time reliability on the real camera (Brief 010, CP 63.6).

Opens the camera through the application's own ``OpenCVCamera`` for each backend in turn and
records, per frame, the arrival time and the driver's sample time (``Frame.sample_ns`` from
``DriverClock``). Reports, per backend: frames, delivered fps, the share of frames with a
usable driver time, interval statistics for both clocks (mean, standard deviation, p99, max),
discontinuities (driver time not increasing or jumping by more than 2.5 frame intervals),
the arrival-minus-driver delay (median, p95, max) and bursts (arrival intervals under 5 ms).
No images are kept.

Usage: python scripts/probe_driver_timestamps.py --seconds 60 --output reports/b10_timestamps.json
"""

from __future__ import annotations

import argparse
import itertools
import json
import statistics
import time
from pathlib import Path

from interactive_scrolling.config.settings import CameraBackend, CameraSettings
from interactive_scrolling.core.platform import disable_power_throttling
from interactive_scrolling.vision.camera import OpenCVCamera


def stats(values: list[float]) -> dict:
    if not values:
        return {}
    ordered = sorted(values)
    return {
        "mean": round(statistics.fmean(values), 2),
        "sd": round(statistics.pstdev(values), 2),
        "p99": round(ordered[min(len(ordered) - 1, int(len(ordered) * 0.99))], 2),
        "max": round(ordered[-1], 2),
    }


def probe(backend: str, seconds: float) -> dict:
    camera = OpenCVCamera(
        CameraSettings(width=1280, height=720, fps=30, backend=CameraBackend(backend))
    )
    camera.open()
    arrivals: list[int] = []
    samples: list[int] = []
    end = time.monotonic() + seconds
    try:
        while time.monotonic() < end:
            frame = camera.read()
            if frame is None:
                continue
            arrivals.append(frame.timestamp_ns)
            samples.append(frame.sample_ns or frame.timestamp_ns)
    finally:
        camera.close()
    clock = camera.driver_clock
    n = len(arrivals)
    arrival_ms = [(b - a) / 1e6 for a, b in itertools.pairwise(arrivals)]
    sample_ms = [(b - a) / 1e6 for a, b in itertools.pairwise(samples)]
    driver_used = [s != a for s, a in zip(samples, arrivals, strict=True)]
    nominal = statistics.median(sample_ms) if sample_ms else 33.3
    jumps = sum(1 for d in sample_ms if d <= 0 or d > 2.5 * nominal)
    delays = sorted(
        (a - s) / 1e6 for a, s, used in zip(arrivals, samples, driver_used, strict=True) if used
    )
    return {
        "backend": backend,
        "frames": n,
        "fps": round((n - 1) / ((arrivals[-1] - arrivals[0]) / 1e9), 2) if n > 1 else 0.0,
        "driver_time_share": round(sum(driver_used) / max(1, n), 3),
        "fallback_frames": clock.fallback_frames if clock is not None else None,
        "arrival_interval_ms": stats(arrival_ms),
        "driver_interval_ms": stats(sample_ms),
        "driver_discontinuities": jumps,
        "arrival_minus_driver_ms": {
            "median": round(delays[len(delays) // 2], 2) if delays else None,
            "p95": round(delays[int(len(delays) * 0.95)], 2) if delays else None,
            "max": round(delays[-1], 2) if delays else None,
        },
        "bursts_under_5ms": sum(1 for d in arrival_ms if d < 5),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seconds", type=float, default=60.0)
    parser.add_argument("--backends", default="msmf,dshow")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    disable_power_throttling()
    report = {"date": time.strftime("%Y-%m-%d %H:%M"), "runs": []}
    for backend in args.backends.split(","):
        try:
            report["runs"].append(probe(backend, args.seconds))
        except Exception as exc:  # report and continue with the next backend
            report["runs"].append({"backend": backend, "error": str(exc)})
    text = json.dumps(report, indent=2)
    print(text)
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
