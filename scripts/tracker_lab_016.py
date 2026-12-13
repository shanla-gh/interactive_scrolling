# ruff: noqa: E501 - report lines
"""Brief 016A (M155): hand tracker comparison on a public photograph with known motion.

No raw-video research recording exists yet, so trackers are compared where the truth is known:
the public MediaPipe sample photograph (``tests/.cache/woman_hands.jpg``, downloaded by the
test suite; no person from this project) is moved along a known path - rest, rhythmic vertical
strokes - with optional motion blur along the motion and sensor noise. Every candidate sees the
identical frame sequence.

Measured per candidate (``HandLandmarkSource`` implementations; the comparison interface):

* detection rate of the reference hand (frames where it is found within ``LOST_PX``);
* landmark error after removing the known displacement (px at 1280 wide): tracking accuracy;
* jitter at rest (std of the index fingertip while the image does not move);
* inference latency p50 / p95 (ms, this computer, nothing else running).

    python scripts/tracker_lab_016.py --json reports/b16a/tracker_lab.json

Limits: one photograph, two hands of one person, a rigid image moved in-plane (no finger
articulation, no depth change, no real blur kernel). Preliminary evidence for choosing what to
measure on Brief 016B video, not a tracker ranking.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
IMAGE = ROOT / "tests" / ".cache" / "woman_hands.jpg"
W, H = 1280, 720
FPS = 30.0


@dataclass(frozen=True)
class Condition:
    name: str
    amplitude_px: float
    period_s: float
    blur: bool
    noise_sigma: float


CONDITIONS = (
    Condition("rest", 0.0, 1.0, False, 0.0),
    Condition("rest_noise", 0.0, 1.0, False, 4.0),
    Condition("strokes_slow", 120.0, 1.2, False, 2.0),
    Condition("strokes_fast", 160.0, 0.5, False, 2.0),
    Condition("strokes_fast_blur", 160.0, 0.5, True, 2.0),
)
SECONDS = 4.0
LOST_PX = 60.0
"""A detection farther than this (median landmark distance) is not the reference hand."""


def base_frame() -> np.ndarray:
    if not IMAGE.is_file():
        raise SystemExit(
            f"{IMAGE} is missing: run the test suite once (it downloads the public sample)"
        )
    bgr = cv2.imread(str(IMAGE))
    canvas = np.full((H, W, 3), 40, np.uint8)
    scale = min(W / bgr.shape[1], H / bgr.shape[0]) * 0.8
    small = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    y0, x0 = (H - small.shape[0]) // 2, (W - small.shape[1]) // 2
    canvas[y0 : y0 + small.shape[0], x0 : x0 + small.shape[1]] = small
    return cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)


def sequence(c: Condition, base: np.ndarray, seed: int = 7):  # type: ignore[no-untyped-def]
    """(t_ms, image, dy_px) per frame: a vertical stroke cycle after a 1 s rest."""
    rng = np.random.default_rng(seed)
    n = int(SECONDS * FPS)
    prev_dy = 0.0
    for i in range(n):
        t = i / FPS
        u = max(t - 1.0, 0.0)
        dy = -c.amplitude_px * 0.5 * (1 - np.cos(2 * np.pi * u / c.period_s)) if u > 0 else 0.0
        m = np.float32([[1, 0, 0], [0, 1, dy]])
        img = cv2.warpAffine(base, m, (W, H), borderMode=cv2.BORDER_REPLICATE)
        if c.blur and abs(dy - prev_dy) >= 2:
            k = int(min(abs(dy - prev_dy), 41)) | 1  # exposure-long smear along the motion
            kernel = np.zeros((k, 1), np.float32)
            kernel[:, 0] = 1.0 / k
            img = cv2.filter2D(img, -1, kernel)
        if c.noise_sigma:
            img = np.clip(img + rng.normal(0, c.noise_sigma, img.shape), 0, 255).astype(np.uint8)
        prev_dy = dy
        yield int(1000 + t * 1000), img, dy


def mediapipe_source(mode: str, max_width: int):  # type: ignore[no-untyped-def]
    """A ``HandLandmarkSource`` (cve.hand_stage): MediaPipe in VIDEO or IMAGE mode."""
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    from interactive_scrolling.cve.hand_stage import inference_input
    from interactive_scrolling.vision.model_assets import default_model_path

    running = vision.RunningMode.VIDEO if mode == "video" else vision.RunningMode.IMAGE
    landmarker = vision.HandLandmarker.create_from_options(
        vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(default_model_path())),
            running_mode=running,
            num_hands=2,
        )
    )

    def process(image_rgb: np.ndarray, timestamp_ms: int) -> list[np.ndarray]:
        small = inference_input(image_rgb, max_width)
        img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(small))
        res = (
            landmarker.detect_for_video(img, timestamp_ms)
            if mode == "video"
            else landmarker.detect(img)
        )
        return [np.array([[p.x * W, p.y * H] for p in hand]) for hand in res.hand_landmarks]

    return process, landmarker.close


CANDIDATES = {
    "mediapipe_video_640": ("video", 640),
    "mediapipe_video_480": ("video", 480),
    "mediapipe_video_320": ("video", 320),
    "mediapipe_image_640": ("image", 640),
}


def evaluate(name: str, base: np.ndarray) -> dict:
    mode, width = CANDIDATES[name]
    out: dict = {}
    for c in CONDITIONS:
        process, close = mediapipe_source(mode, width)
        reference = None
        detected, errors, rest_tips, lat = 0, [], [], []
        for t_ms, img, dy in sequence(c, base):
            t0 = time.perf_counter()
            hands = process(img, t_ms)
            lat.append((time.perf_counter() - t0) * 1000)
            if not hands:
                continue
            if reference is None:
                if dy == 0.0:  # the reference: the photograph's right-most hand at rest
                    reference = max(hands, key=lambda h: h[0, 0]).copy()
                    detected += 1
                continue
            # The detection nearest the reference *moved by the known displacement*: the
            # photograph has two hands, and matching to the resting position would swap them
            # once the image has moved (a measurement error found in the first run).
            truth = reference + np.array([0.0, dy])
            hand = min(hands, key=lambda h: float(np.median(np.hypot(*(h - truth).T))))
            error = float(np.median(np.hypot(*(hand - truth).T)))
            if error > LOST_PX:
                continue  # the reference hand is not among the detections: missed
            detected += 1
            errors.append(error)
            if dy == 0.0:
                rest_tips.append(hand[8].copy())
        close()
        n = int(SECONDS * FPS)
        lat_sorted = sorted(lat[5:])
        out[c.name] = {
            "detection_rate": round(detected / n, 3),
            "median_landmark_error_px": round(statistics.median(errors), 2) if errors else None,
            "p95_landmark_error_px": round(sorted(errors)[int(0.95 * len(errors))], 2)
            if errors
            else None,
            "rest_tip_jitter_px": round(float(np.linalg.norm(np.std(rest_tips, axis=0))), 2)
            if len(rest_tips) > 2
            else None,
            "latency_p50_ms": round(statistics.median(lat_sorted), 2),
            "latency_p95_ms": round(lat_sorted[int(0.95 * len(lat_sorted))], 2),
        }
    return out


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--candidates", default=",".join(CANDIDATES))
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    from cve_lab import environment

    base = base_frame()
    result: dict = {
        "environment": environment(),
        "image": IMAGE.name,
        "conditions": [vars(c) for c in CONDITIONS],
        "candidates": {},
    }
    print(
        f"{'candidate':22s} {'condition':18s} {'detect':>6s} {'err p50':>8s} {'err p95':>8s} {'jitter':>7s} {'lat p50':>8s} {'lat p95':>8s}"
    )
    for name in [n.strip() for n in args.candidates.split(",") if n.strip()]:
        res = evaluate(name, base)
        result["candidates"][name] = res
        for cond, r in res.items():
            print(
                f"{name:22s} {cond:18s} {r['detection_rate']:6.2f} {r['median_landmark_error_px']!s:>8s} {r['p95_landmark_error_px']!s:>8s} {r['rest_tip_jitter_px']!s:>7s} {r['latency_p50_ms']:8.2f} {r['latency_p95_ms']:8.2f}"
            )
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(f"written {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
