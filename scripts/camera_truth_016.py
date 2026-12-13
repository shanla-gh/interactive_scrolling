"""Brief 016A (M154): how many *new* images per second the camera delivers, by three repeat
definitions applied to the same frames.

* exact: bit-identical to the previous frame (`cve.camera_truth.RepeatDetector`, used by the app);
* maxdiff2: no full-resolution grey pixel differs by more than 2 (Brief 015.2 file analysis);
* small: identical after a 160x90 area downscale (Brief 015 camera benchmark).

Frames are analysed in memory and never stored, shown or transmitted; only counts are printed.

    .venv\\Scripts\\python.exe scripts\\camera_truth_016.py --seconds 10 --json camera.json
"""

from __future__ import annotations

import argparse
import itertools
import json
import platform
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from interactive_scrolling.cve.camera_truth import (  # noqa: E402
    RepeatDetector,
    approximate_brightness,
)

BACKENDS = {"msmf": cv2.CAP_MSMF, "dshow": cv2.CAP_DSHOW}


def measure(index: int, backend: str, width: int, height: int, fps: float, seconds: float) -> dict:
    cap = cv2.VideoCapture(index, BACKENDS[backend])
    if not cap.isOpened():
        return {"error": "camera did not open"}
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        cap.set(cv2.CAP_PROP_FPS, fps)
        claimed = cap.get(cv2.CAP_PROP_FPS)
        for _ in range(15):  # exposure settles; not counted
            cap.read()
        exact = RepeatDetector()
        prev_grey = prev_small = None
        counts = {"exact": 0, "maxdiff2": 0, "small": 0}
        arrivals, brightness, sizes = [], [], set()
        disagreements = 0
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            ok, frame = cap.read()
            if not ok:
                break
            arrivals.append(time.perf_counter_ns())
            sizes.add((frame.shape[1], frame.shape[0]))
            grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
            verdict = {
                "exact": exact.check(frame.copy()),
                "maxdiff2": prev_grey is not None and int(cv2.absdiff(grey, prev_grey).max()) <= 2,
                "small": prev_small is not None and np.array_equal(small, prev_small),
            }
            for k, v in verdict.items():
                counts[k] += bool(v)
            disagreements += len(set(verdict.values())) > 1
            prev_grey, prev_small = grey, small
            brightness.append(approximate_brightness(frame))
    finally:
        cap.release()
    n = len(arrivals)
    duration = (arrivals[-1] - arrivals[0]) / 1e9 if n > 1 else 0.0
    intervals = [(b - a) / 1e6 for a, b in itertools.pairwise(arrivals)]

    def rate(k: str) -> float | None:
        return round((n - counts[k] - 1) / duration, 2) if duration else None

    return {
        "requested": f"{width}x{height}@{fps:g}",
        "backend": backend,
        "driver_claims_fps": claimed,
        "delivered_sizes": sorted(sizes),
        "frames": n,
        "seconds": round(duration, 2),
        "delivered_fps": round((n - 1) / duration, 2) if duration else None,
        "repeats": counts,
        "unique_fps": {k: rate(k) for k in counts},
        "frames_where_methods_disagree": disagreements,
        "interval_ms": {
            "median": round(statistics.median(intervals), 1) if intervals else None,
            "p95": round(sorted(intervals)[int(0.95 * (len(intervals) - 1))], 1)
            if intervals
            else None,
        },
        "approximate_brightness_mean": round(statistics.fmean(brightness), 1)
        if brightness
        else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--backend", default="msmf", choices=sorted(BACKENDS))
    ap.add_argument("--modes", default="1280x720@30,640x480@30")
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    results = []
    for mode in args.modes.split(","):
        size, fps = mode.split("@")
        w, h = (int(v) for v in size.split("x"))
        r = measure(args.index, args.backend, w, h, float(fps), args.seconds)
        results.append(r)
        print(json.dumps(r))
    report = {
        "local_time": datetime.now().isoformat(timespec="minutes"),
        "platform": platform.platform(),
        "opencv": cv2.__version__,
        "note": "frames analysed in memory only; nothing stored",
        "results": results,
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
