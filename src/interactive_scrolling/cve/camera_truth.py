"""Frame truth: what the camera actually delivers (Brief 016A, CP 154.3-154.4).

Brief 015.2 measured that the laptop camera, set to 30 fps, delivered only about 15 *new*
images per second in evening light: half the frames repeated the previous image. A nominal or
even a measured *delivered* rate therefore says little about how often the hand is really
observed. This module measures it live, on the capture thread, at negligible cost.

Definitions (``docs/research/CAMERA_PERFORMANCE_016.md``):

* **requested fps**: what the application asked the driver for;
* **driver-reported fps**: what the driver claims after negotiation (``CAP_PROP_FPS``); not
  evidence (DirectShow claims 60 when asked and delivers 30);
* **delivered fps**: frames that arrive in the application per second (host arrival clock);
* **unique fps**: delivered frames that are not an *exact repeat* of the previous frame;
* **driver interval**: Media Foundation's per-frame sample time difference, when reported.

**Repeat criterion.** A frame is a repeat only when it is *bit-identical* to the previous one.
Two distinct exposures of a real sensor are never bit-identical at full resolution (sensor
noise), even of a static scene, while a driver that pads a slow sensor to a nominal rate
re-delivers the same buffer (or re-decodes the same compressed frame, which is deterministic).
The criterion can therefore under-count repeats (a driver that re-encodes a repeated frame
differently would not be caught) but does not over-count them on a physical camera. A
noise-free synthetic image is the exception: identical generated frames are repeats by this
definition, which is correct for what they are. The research analyzer's tolerance-based count
(``research.analysis.unique_frames``, max difference 2 grey levels) is reported separately as
"near-identical" and is an upper bound.

Cost: a strided comparison (1/64 of the pixels) decides almost every distinct frame; only a
candidate repeat is compared in full (about 0.3 ms at 1280x720).
"""

from __future__ import annotations

import itertools
import statistics
import threading
from collections import deque
from dataclasses import dataclass

import numpy as np

NS = 1_000_000_000


class RepeatDetector:
    """Detects exact repeats of the previous frame of one camera session."""

    def __init__(self, stride: int = 8) -> None:
        self._stride = max(1, stride)
        self._previous: np.ndarray | None = None
        self.unverifiable = 0
        """Frames that shared memory with the previous one (a capture source reusing its output
        buffer): such a pair cannot be compared and is never called a repeat."""

    def reset(self) -> None:
        self._previous = None

    def check(self, image: np.ndarray) -> bool:
        """``True`` if ``image`` is bit-identical to the previous image given to ``check``."""
        previous, self._previous = self._previous, image
        if previous is None or previous.shape != image.shape or previous.dtype != image.dtype:
            return False
        if np.may_share_memory(previous, image):
            self.unverifiable += 1
            return False
        s = self._stride
        if not np.array_equal(previous[::s, ::s], image[::s, ::s]):
            return False
        return bool(np.array_equal(previous, image))


def approximate_brightness(image: np.ndarray, stride: int = 16) -> float:
    """Mean of a strided sample of all channels (0-255). An exposure indicator only: it is not a
    calibrated luminance and depends on the scene and the camera's automatic exposure."""
    return float(image[::stride, ::stride].mean())


@dataclass(frozen=True, slots=True)
class FrameTruth:
    """A snapshot over the monitor's window. ``None`` means "not enough data"."""

    frames: int
    window_s: float
    requested_fps: float | None
    driver_reported_fps: float | None
    delivered_fps: float | None
    unique_fps: float | None
    repeat_share: float | None
    longest_repeat_run: int
    arrival_interval_median_ms: float | None
    arrival_interval_p95_ms: float | None
    arrival_interval_max_ms: float | None
    driver_interval_median_ms: float | None
    brightness: float | None
    unverifiable_frames: int

    def as_dict(self) -> dict:
        return {
            name: (round(v, 3) if isinstance(v, float) else v)
            for name, v in ((field, getattr(self, field)) for field in self.__dataclass_fields__)
        }


class FrameRateMonitor:
    """Rolling measurement of delivered versus unique frames (thread-safe).

    ``observe`` runs on the capture thread for every delivered frame; ``snapshot`` may be called
    from any thread. Only the last ``window_s`` seconds are kept (bounded memory).
    """

    def __init__(self, window_s: float = 3.0, max_frames: int = 1024) -> None:
        self.window_s = window_s
        self._lock = threading.Lock()
        self._frames: deque[tuple[int, int | None, bool]] = deque(maxlen=max_frames)
        self._detector = RepeatDetector()
        self._brightness: float | None = None
        self._requested: float | None = None
        self._reported: float | None = None
        self.total_frames = 0
        self.total_repeats = 0

    def start_session(self, requested_fps: float | None, driver_reported_fps: float | None) -> None:
        with self._lock:
            self._frames.clear()
            self._detector.reset()
            self._brightness = None
            self._requested = requested_fps
            self._reported = driver_reported_fps if driver_reported_fps else None
            self.total_frames = 0
            self.total_repeats = 0

    def observe(self, image: np.ndarray, arrival_ns: int, sample_ns: int | None = None) -> bool:
        """Record one delivered frame; returns whether it repeats the previous image."""
        repeat = self._detector.check(image)
        brightness = None if repeat else approximate_brightness(image)
        with self._lock:
            self._frames.append((arrival_ns, sample_ns, repeat))
            self.total_frames += 1
            self.total_repeats += repeat
            if brightness is not None:
                b = self._brightness
                self._brightness = brightness if b is None else 0.9 * b + 0.1 * brightness
        return repeat

    def snapshot(self, now_ns: int | None = None) -> FrameTruth:
        with self._lock:
            frames = list(self._frames)
            brightness = self._brightness
            requested, reported = self._requested, self._reported
            unverifiable = self._detector.unverifiable
        if frames:
            end = now_ns if now_ns is not None else frames[-1][0]
            frames = [f for f in frames if f[0] >= end - int(self.window_s * NS)]
        n = len(frames)
        delivered = unique = share = None
        med = p95 = mx = driver = None
        longest = run = 0
        for _, _, repeat in frames:
            run = run + 1 if repeat else 0
            longest = max(longest, run)
        if n >= 2:
            span = (frames[-1][0] - frames[0][0]) / NS
            repeats = sum(1 for f in frames[1:] if f[2])
            if span > 0:
                delivered = (n - 1) / span
                unique = (n - 1 - repeats) / span
            share = repeats / (n - 1)
            intervals = [(b[0] - a[0]) / 1e6 for a, b in itertools.pairwise(frames)]
            med = statistics.median(intervals)
            ordered = sorted(intervals)
            p95 = ordered[min(len(ordered) - 1, round(0.95 * (len(ordered) - 1)))]
            mx = ordered[-1]
            samples = [
                (b[1] - a[1]) / 1e6
                for a, b in itertools.pairwise(frames)
                if a[1] is not None and b[1] is not None and b[1] > a[1]
            ]
            driver = statistics.median(samples) if samples else None
        return FrameTruth(
            frames=n,
            window_s=self.window_s,
            requested_fps=requested,
            driver_reported_fps=reported,
            delivered_fps=delivered,
            unique_fps=unique,
            repeat_share=share,
            longest_repeat_run=longest,
            arrival_interval_median_ms=med,
            arrival_interval_p95_ms=p95,
            arrival_interval_max_ms=mx,
            driver_interval_median_ms=driver,
            brightness=brightness,
            unverifiable_frames=unverifiable,
        )
