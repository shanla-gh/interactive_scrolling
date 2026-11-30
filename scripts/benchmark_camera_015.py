# ruff: noqa: E501 - report lines
"""Brief 015 (M129): camera discovery and benchmark - real delivered frames, nothing stored.

For every camera index and backend that opens (integrated webcam, USB webcam, virtual cameras
such as iPhone bridges): the requested mode, what the driver claims, and what is **measured**:

* unique frames per second (a frame identical to the previous one is a repeat - virtual
  cameras and some drivers repeat frames to fill a nominal rate);
* host arrival interval median / p95 / max and the share of intervals over 1.5 periods;
* Media Foundation's per-frame sample time (``CAP_PROP_POS_MSEC``) interval, when reported
  (a driver timestamp, not optical latency);
* hand-model inference time at the delivered size (processing latency of this computer);
* process CPU and memory while reading;
* the storage a research recording of this mode needs (frames JPEG-encoded at the recorder's
  quality in memory, sizes averaged, images discarded);
* image indicators: mean brightness, and the noise of a still scene estimated from frame
  differences (a rough exposure / gain indicator).

Frames are analysed in memory only. Host arrival timestamps say nothing about optical capture
latency; no such claim is made.

Usage:
    python scripts/benchmark_camera_015.py --discover
    python scripts/benchmark_camera_015.py --index 0 --backend msmf --modes 1280x720@30,1280x720@60,1920x1080@30 --seconds 6 --json out.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

import cv2
import numpy as np
import psutil

BACKENDS = {"msmf": cv2.CAP_MSMF, "dshow": cv2.CAP_DSHOW}


def discover(max_index: int = 6) -> list[dict]:
    found = []
    for name, api in BACKENDS.items():
        for i in range(max_index):
            cap = cv2.VideoCapture(i, api)
            ok = cap.isOpened() and cap.read()[0]
            if ok:
                found.append(
                    {
                        "index": i,
                        "backend": name,
                        "default_size": [
                            int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                            int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                        ],
                        "claimed_fps": cap.get(cv2.CAP_PROP_FPS),
                    }
                )
            cap.release()
    return found


def measure(
    index: int, backend: str, width: int, height: int, fps: float, seconds: float, tracker=None
) -> dict:  # type: ignore[no-untyped-def]
    cap = cv2.VideoCapture(index, BACKENDS[backend])
    if not cap.isOpened():
        return {"error": "could not open"}
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    cap.set(cv2.CAP_PROP_FPS, fps)
    claimed = {
        "size": [int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))],
        "fps": cap.get(cv2.CAP_PROP_FPS),
    }
    for _ in range(10):  # let exposure settle
        cap.read()
    proc = psutil.Process()
    proc.cpu_percent(None)
    arrivals, samples, uniques, repeats = [], [], 0, 0
    prev = None
    diffs, brightness, sizes, infer, jpeg = [], [], set(), [], []
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        ok, frame = cap.read()
        t = time.perf_counter_ns()
        if not ok:
            continue
        arrivals.append(t)
        sizes.add((frame.shape[1], frame.shape[0]))
        ms = cap.get(cv2.CAP_PROP_POS_MSEC)
        if ms and ms > 0:
            samples.append(ms)
        small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA).astype(np.int16)
        if prev is not None and np.array_equal(small, prev):
            repeats += 1
        else:
            uniques += 1
            if prev is not None:
                diffs.append(float(np.abs(small - prev).mean()))
        prev = small
        brightness.append(float(small.mean()))
        if len(jpeg) < 60 and len(arrivals) % 3 == 0:
            # Research recordings store MJPG at quality 95: the encoded size of real frames
            # gives the storage need. Encoded in memory and discarded.
            jpeg.append(len(cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]))
        if tracker is not None and len(infer) < 60:
            t0 = time.perf_counter()
            tracker.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), t // 1_000_000)
            infer.append((time.perf_counter() - t0) * 1000)
    cpu = proc.cpu_percent(None) / psutil.cpu_count()
    cap.release()
    iv = np.diff(arrivals) / 1e6 if len(arrivals) > 1 else np.array([0.0])
    period = 1000.0 / fps
    dur = (arrivals[-1] - arrivals[0]) / 1e9 if len(arrivals) > 1 else 0.0
    siv = np.diff(samples) if len(samples) > 1 else np.array([])
    return {
        "requested": [width, height, fps],
        "claimed": claimed,
        "delivered_sizes": sorted(sizes),
        "frames": len(arrivals),
        "delivered_fps": round((len(arrivals) - 1) / dur, 2) if dur else None,
        "unique_fps": round(uniques / dur, 2) if dur else None,
        "repeated_frames": repeats,
        "arrival_interval_ms": {
            "median": round(float(np.median(iv)), 2),
            "p95": round(float(np.percentile(iv, 95)), 2),
            "max": round(float(iv.max()), 2),
        },
        "late_share": round(float((iv > 1.5 * period).mean()), 3),
        "driver_interval_ms": None
        if not len(siv)
        else {
            "median": round(float(np.median(siv)), 2),
            "p95": round(float(np.percentile(siv, 95)), 2),
        },
        "inference_ms": None
        if not infer
        else {
            "median": round(statistics.median(infer), 1),
            "p95": round(sorted(infer)[int(0.95 * (len(infer) - 1))], 1),
        },
        "cpu_percent_of_machine": round(cpu, 2),
        "research_mb_per_minute": round(statistics.mean(jpeg) * (uniques / dur) * 60 / 2**20)
        if jpeg and dur
        else None,
        "rss_mb": round(proc.memory_info().rss / 2**20),
        "brightness_mean": round(statistics.mean(brightness), 1) if brightness else None,
        "frame_diff_mean": round(statistics.median(diffs), 2) if diffs else None,
        "possible_virtual_or_repeating": repeats > 0.1 * max(1, len(arrivals)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--discover", action="store_true")
    parser.add_argument("--index", type=int, default=0)
    parser.add_argument("--backend", default="msmf", choices=list(BACKENDS))
    parser.add_argument("--modes", default="1280x720@30,1280x720@60,1920x1080@30,640x480@30")
    parser.add_argument("--seconds", type=float, default=6.0)
    parser.add_argument(
        "--inference", action="store_true", help="also time the hand model per frame"
    )
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    report: dict = {}
    if args.discover:
        report["devices"] = discover()
        print(json.dumps(report["devices"], indent=1))
    else:
        tracker = None
        if args.inference:
            from interactive_scrolling.config.settings import TrackingSettings
            from interactive_scrolling.vision.hand_tracker import MediaPipeHandTracker
            from interactive_scrolling.vision.model_assets import default_model_path

            tracker = MediaPipeHandTracker(TrackingSettings(), default_model_path())
        report["device"] = {"index": args.index, "backend": args.backend}
        report["modes"] = []
        for mode in args.modes.split(","):
            size, fps = mode.split("@")
            w, h = (int(v) for v in size.split("x"))
            r = measure(args.index, args.backend, w, h, float(fps), args.seconds, tracker)
            report["modes"].append(r)
            print(
                f"{mode:16s} claimed {r.get('claimed')} delivered {r.get('delivered_sizes')} {r.get('delivered_fps')} fps, unique {r.get('unique_fps')} fps, repeats {r.get('repeated_frames')}, interval p95 {r.get('arrival_interval_ms', {}).get('p95')} ms, inference {r.get('inference_ms')}, research {r.get('research_mb_per_minute')} MB/min"
            )
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
