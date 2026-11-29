"""Gaze heatmap, video mapping and the drawing layer (Brief 011)."""

from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPainter

from interactive_scrolling.gaze import heatmap as hm
from interactive_scrolling.gaze.mapping import from_video, to_video
from interactive_scrolling.ui.gaze_layer import GazeLayer


def test_mapping_uses_the_actual_video_rectangle() -> None:
    # Widget at global (100, 50); the Short drawn at (40, 10) with 300 x 533 inside it.
    rect = (40.0, 10.0, 300.0, 533.0)
    centre = to_video((100 + 40 + 150, 50 + 10 + 266.5), (100, 50), rect)
    assert centre is not None and centre.inside
    assert centre.u == pytest.approx(0.5) and centre.v == pytest.approx(0.5)
    margin = to_video((100 + 20, 50 + 100), (100, 50), rect)  # in the empty margin
    assert margin is not None and not margin.inside and margin.u < 0
    assert to_video((0, 0), (0, 0), (0, 0, 0, 10)) is None
    # The same relative point in a larger video maps to the same u, v.
    big = (80.0, 0.0, 600.0, 1066.0)
    x, y = from_video(0.3, 0.7, big)
    again = to_video((x, y), (0, 0), big)
    assert again.u == pytest.approx(0.3) and again.v == pytest.approx(0.7)


def test_heatmap_counts_elapsed_time_not_frames() -> None:
    h = hm.Heatmap()
    t = 0.0
    for _ in range(31):  # 1 s at 30 observations per second (30 intervals)
        h.add(t, 0.5, 0.5)
        t += 1 / 30
    fast = h.total_s
    h2 = hm.Heatmap()
    t = 0.0
    for _ in range(11):  # the same second at 10 per second (10 intervals)
        h2.add(t, 0.5, 0.5)
        t += 0.1
    assert fast == pytest.approx(1.0, abs=0.01) and h2.total_s == pytest.approx(1.0, abs=0.01)


def test_heatmap_clamps_gaps_and_ignores_outside_and_invalid() -> None:
    h = hm.Heatmap()
    h.add(0.0, 0.5, 0.5)
    h.add(10.0, 0.5, 0.5)  # a 10 s gap counts at most MAX_DT_S
    assert h.total_s == pytest.approx(hm.MAX_DT_S)
    h.add(10.1, 1.3, 0.5)  # outside the video
    h.add(10.2, None, None)  # no valid gaze
    assert h.total_s == pytest.approx(hm.MAX_DT_S)


def test_current_short_mode_resets_on_a_new_verified_short() -> None:
    h = hm.Heatmap(mode="short")
    h.set_context("a")
    h.add(0.0, 0.2, 0.2)
    h.add(0.1, 0.2, 0.2)
    assert h.total_s > 0
    assert not h.set_context("a")  # the same Short: kept
    assert h.set_context("b") and h.total_s == 0 and float(h.grid.sum()) == 0


def test_recent_mode_decays_and_keeps_data_across_shorts() -> None:
    h = hm.Heatmap(mode="recent")
    h.set_context("a")
    h.add(0.0, 0.2, 0.2)
    h.add(0.2, 0.2, 0.2)
    before = h.total_s
    assert not h.set_context("b") and h.total_s == before
    t = 0.2
    for _ in range(int(hm.HALF_LIFE_S / 0.2)):
        t += 0.2
        h.add(t, None, None)
    assert h.total_s == pytest.approx(before / 2, rel=0.05)


def test_kernel_width_follows_measured_accuracy_with_a_floor() -> None:
    h = hm.Heatmap()
    h.set_uncertainty(0.02)
    assert h.sigma == hm.MIN_SIGMA
    h.set_uncertainty(0.25)
    assert h.sigma == 0.25
    h.set_uncertainty(None)
    assert h.sigma == hm.DEFAULT_SIGMA


def test_combined_heatmap_is_participant_normalized() -> None:
    a, b = hm.Heatmap(), hm.Heatmap()
    t = 0.0
    for _ in range(100):  # A watched for 10 s at the top
        a.add(t, 0.5, 0.1)
        t += 0.1
    t = 0.0
    for _ in range(5):  # B only for 0.5 s at the bottom
        b.add(t, 0.5, 0.9)
        t += 0.1
    combined = hm.combined([a, b])
    assert combined.sum() == pytest.approx(1.0)
    top, bottom = combined[: hm.ROWS // 2].sum(), combined[hm.ROWS // 2 :].sum()
    assert top == pytest.approx(bottom, rel=0.05)  # equal weight despite 20x more time
    assert hm.combined([]).sum() == 0


def test_heat_colours_progress_and_stay_transparent_when_empty() -> None:
    assert hm.colour(0.0)[3] == 0
    low, high = hm.colour(0.2), hm.colour(1.0)
    assert low[2] > low[0]  # cool at low density
    assert high[0] > high[2] and high[3] == hm.MAX_ALPHA  # red, most opaque at the peak
    assert hm.colour(0.08)[3] == 0  # low density is not drawn (no tint over the whole Short)


def test_layer_trail_breaks_at_gaps_and_paints_cheaply(qapp) -> None:  # type: ignore[no-untyped-def]
    layer = GazeLayer(view="point_heatmap")
    layer.view = "trail"
    track = layer.local
    track.add(0.0, 0.2, 0.2, True)
    track.add(0.1, 0.25, 0.2, True)
    track.add(0.2, None, None, False)  # tracking gap
    track.add(0.3, 0.6, 0.6, True)
    segments = {p[3] for p in track.trail}
    assert len(segments) == 2
    trail_image = QImage(300, 500, QImage.Format.Format_ARGB32)
    trail_image.fill(0)
    trail_painter = QPainter(trail_image)
    layer.paint(trail_painter, QRectF(0, 0, 300, 500), now=0.35)  # the trail itself draws
    trail_painter.end()
    assert trail_image.pixelColor(int(0.225 * 300), int(0.2 * 500)).alpha() > 0
    layer.view = "point_heatmap"
    for i in range(40):
        layer.heat_local.add(i * 0.1, 0.4, 0.6)
    image = QImage(400, 711, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    layer.paint(painter, QRectF(0, 0, 400, 711), now=0.35)
    painter.end()
    assert layer.heat_image() is not None
    assert np.median(list(layer.paint_ms)) < 20
    # The heatmap image is rebuilt only when the data changed.
    first = layer.heat_image()
    assert layer.heat_image() is first


def test_vectorized_colours_match_the_reference_colour() -> None:
    values = np.linspace(0, 1, 501)
    fast = hm.colours(values.reshape(1, -1))[0]
    for value, got in zip(values, fast, strict=True):
        expected = np.array(hm.colour(float(value)))
        assert np.abs(got.astype(int) - expected).max() <= 1, (value, got, expected)


def test_the_standard_diagnostics_export_contains_no_gaze_data() -> None:
    """Brief 011 privacy rule: no private gaze telemetry in the standard diagnostic export."""
    import json
    from dataclasses import replace

    from interactive_scrolling.services import offline_services

    services = offline_services()
    services.user_settings = replace(
        services.user_settings,
        effects=replace(services.user_settings.effects, gaze_view="point_heatmap", gaze_share=True),
    )
    text = json.dumps(services.diagnostics_report()).lower()
    assert "gaze" not in text and "heat" not in text and "calibration" not in text
