"""Brief 016A (M162): rendering cost of RGB hand feedback (offscreen QPainter, 640x480).

    python scripts/bench_hand_feedback_016.py

Paints the same pointing hand with every default overlay layer: without feedback (static
colour), with feedback at rest, and with feedback mid-fade. Reports the median and p95 paint
time per hand. Offscreen raster painting; absolute numbers differ from the on-screen widget.
"""

from __future__ import annotations

import os
import statistics
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QGuiApplication, QImage, QPainter

from interactive_scrolling.config.settings import OverlaySettings
from interactive_scrolling.research.synthetic_hand import POINTING, make_observation
from interactive_scrolling.vision.landmarks import Handedness, TrackingResult
from interactive_scrolling.visualization.geometry import ViewTransform
from interactive_scrolling.visualization.hand_feedback import HandFeedback
from interactive_scrolling.visualization.overlay import OverlayRenderer

N = 1000
ROUNDS = 5


def run(renderer: OverlayRenderer, setup=None) -> list[float]:  # type: ignore[no-untyped-def]
    image = QImage(640, 480, QImage.Format.Format_ARGB32_Premultiplied)
    tracking = TrackingResult(0, 1, 640, 480, (make_observation(POINTING, (320, 260), 95.0),))
    transform = ViewTransform.fit(640, 480, 640, 480)
    options = OverlaySettings()
    out = []
    for _ in range(N):
        if setup:
            setup()
        image.fill(0)
        painter = QPainter(image)
        t0 = time.perf_counter_ns()
        renderer.paint(painter, transform, tracking, None, options)
        out.append((time.perf_counter_ns() - t0) / 1e3)
        painter.end()
    return out


def main() -> None:
    _app = QGuiApplication.instance() or QGuiApplication([])
    static = OverlayRenderer()
    with_feedback = OverlayRenderer()
    with_feedback.feedback = HandFeedback(reduced_motion=lambda: False)
    fading = OverlayRenderer()
    clock = [0]
    fb = HandFeedback(reduced_motion=lambda: False, clock_ns=lambda: clock[0])
    fading.feedback = fb

    def keep_fading() -> None:
        clock[0] += 500_000_000
        fb.acknowledge(Handedness.RIGHT)
        clock[0] += 80_000_000  # half-way through the fade

    cases = (
        ("static colour (no feedback)", static, None),
        ("feedback, at rest", with_feedback, None),
        ("feedback, mid-fade", fading, keep_fading),
    )
    for _, renderer, setup in cases:
        run(renderer, setup)  # warm-up
    samples: dict[str, list[float]] = {name: [] for name, _, _ in cases}
    for _ in range(ROUNDS):  # interleaved: drift and thermal effects hit every case alike
        for name, renderer, setup in cases:
            samples[name].extend(run(renderer, setup))
    for name, times in samples.items():
        times.sort()
        p95 = times[int(0.95 * len(times))]
        print(f"{name:30s} median {statistics.median(times):7.1f} us   p95 {p95:7.1f} us")


if __name__ == "__main__":
    main()
