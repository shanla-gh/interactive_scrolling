"""Brief 016A (CP 154.3): delivered versus unique frames, and what the repeat test can establish."""

from __future__ import annotations

import numpy as np
import pytest

from interactive_scrolling.cve.camera_truth import (
    FrameRateMonitor,
    RepeatDetector,
    approximate_brightness,
)

PERIOD_NS = 33_333_333


def scene(seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.integers(30, 200, size=(72, 128, 3), dtype=np.uint8)


def exposure(base: np.ndarray, rng: np.random.Generator, sigma: float = 1.5) -> np.ndarray:
    """A new exposure of a *static* scene: the same picture plus sensor noise."""
    noisy = base.astype(np.float32) + rng.normal(0, sigma, base.shape)
    return np.clip(np.rint(noisy), 0, 255).astype(np.uint8)


def test_static_scene_with_sensor_noise_is_not_a_repeat() -> None:
    """A still scene is not a repeated exposure: real sensor noise makes every exposure
    differ somewhere, and the exact criterion never calls such frames repeats."""
    rng = np.random.default_rng(1)
    base = scene()
    detector = RepeatDetector()
    assert [detector.check(exposure(base, rng)) for _ in range(50)] == [False] * 50


def test_bit_identical_copy_is_a_repeat() -> None:
    detector = RepeatDetector()
    image = scene()
    assert detector.check(image) is False
    assert detector.check(image.copy()) is True


def test_difference_off_the_sampling_grid_is_still_seen() -> None:
    detector = RepeatDetector(stride=8)
    image = scene()
    other = image.copy()
    other[3, 5, 1] ^= 1  # one pixel, one level, not on the strided grid
    detector.check(image)
    assert detector.check(other) is False


def test_reused_buffer_is_unverifiable_not_a_repeat() -> None:
    detector = RepeatDetector()
    image = scene()
    detector.check(image)
    assert detector.check(image) is False  # the same array object: cannot compare
    assert detector.unverifiable == 1


def test_resolution_change_restarts_the_comparison() -> None:
    detector = RepeatDetector()
    detector.check(scene())
    assert detector.check(np.zeros((36, 64, 3), np.uint8)) is False


def feed(monitor: FrameRateMonitor, pattern: list[bool], seconds: float = 2.0) -> None:
    rng = np.random.default_rng(2)
    base = scene()
    image = exposure(base, rng)
    n = int(seconds * 30)
    for i in range(n):
        # A new exposure, or the driver re-delivering the previous image.
        image = image.copy() if pattern[i % len(pattern)] else exposure(base, rng)
        t = 1_000_000_000 + i * PERIOD_NS
        monitor.observe(image, t, sample_ns=t - 5_000_000)


def test_padded_15_fps_reads_as_30_delivered_15_unique() -> None:
    """The Brief 015.2 evening finding: 30 frames per second, every second one a repeat."""
    monitor = FrameRateMonitor(window_s=3.0)
    monitor.start_session(30.0, 30.0)
    feed(monitor, [False, True])
    truth = monitor.snapshot()
    assert truth.delivered_fps == pytest.approx(30.0, rel=0.01)
    assert truth.unique_fps == pytest.approx(15.0, rel=0.05)
    assert truth.repeat_share == pytest.approx(0.5, abs=0.02)
    assert truth.longest_repeat_run == 1
    assert truth.driver_interval_median_ms == pytest.approx(33.33, abs=0.01)
    assert truth.requested_fps == 30.0
    assert truth.brightness is not None


def test_true_30_fps_has_no_repeats() -> None:
    monitor = FrameRateMonitor()
    monitor.start_session(30.0, None)
    feed(monitor, [False])
    truth = monitor.snapshot()
    assert truth.unique_fps == pytest.approx(truth.delivered_fps)
    assert truth.repeat_share == 0.0
    assert truth.driver_reported_fps is None


def test_window_keeps_only_recent_frames() -> None:
    monitor = FrameRateMonitor(window_s=1.0)
    monitor.start_session(30.0, 30.0)
    feed(monitor, [False], seconds=3.0)
    truth = monitor.snapshot()
    assert 29 <= truth.frames <= 32
    assert monitor.total_frames == 90


def test_new_session_resets() -> None:
    monitor = FrameRateMonitor()
    monitor.start_session(30.0, 30.0)
    feed(monitor, [False, True])
    monitor.start_session(60.0, 30.0)
    truth = monitor.snapshot()
    assert truth.frames == 0 and truth.delivered_fps is None and truth.requested_fps == 60.0


def test_brightness_is_an_indicator_in_grey_levels() -> None:
    assert approximate_brightness(np.full((64, 64, 3), 40, np.uint8)) == pytest.approx(40.0)
