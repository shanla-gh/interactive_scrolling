"""Brief 013, M99: gaze with YouTube in a half-screen browser window (Normal Mode).

Before Brief 013 every gaze point was mapped onto the app's own Short preview only; with the
Short in a browser window beside the app, every point was "outside the video" and nothing was
drawn or accumulated. SCRIPTED gaze points (no person, no camera)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.gaze.engine import GazeSample, State
from interactive_scrolling.gaze.mapping import browser_video_rect
from interactive_scrolling.integrations.youtube import protocol
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from tests.helpers import camera_factory


def test_browser_rectangle_at_100_percent_zoom() -> None:
    # Edge snapped to the right half of a 1536 x 864 logical screen (125 % Windows scaling,
    # devicePixelRatio 1.25 at 100 % zoom): window frame 8 px, toolbar 80 px.
    window = (768.0, 0.0, 768.0, 824.0, 752.0, 736.0, 1.25)
    x, y, w, h = browser_video_rect((200.0, 40.0, 360.0, 640.0), window, 1.25)
    assert (x, y, w, h) == pytest.approx((768 + 8 + 200, 80 + 40, 360, 640))


def test_browser_rectangle_with_browser_zoom() -> None:
    # 125 % browser zoom on the same screen: CSS pixels are 1.25 logical pixels.
    window = (768.0, 0.0, 768.0, 824.0, 601.6, 588.8, 1.5625)
    x, y, w, h = browser_video_rect((160.0, 32.0, 288.0, 512.0), window, 1.25)
    assert (w, h) == pytest.approx((360, 640))
    assert x == pytest.approx(768 + 8 + 200, abs=1)
    assert y == pytest.approx(80 + 40, abs=1)


def test_the_extension_report_carries_the_window_geometry() -> None:
    shorts = {
        "tab_id": 1,
        "is_shorts": True,
        "visible": True,
        "has_video": True,
        "video_rect": {"x": 200, "y": 40, "w": 360, "h": 640},
        "window": {"sx": 768, "sy": 0, "ow": 768, "oh": 824, "iw": 752, "ih": 736, "dpr": 1.25},
    }
    tab = protocol._parse_shorts(shorts)
    assert tab.video_rect == (200, 40, 360, 640) and tab.window[6] == 1.25  # type: ignore[index]
    shorts["window"] = {"sx": 0, "sy": 0, "ow": 1, "oh": 1, "iw": 1, "ih": 1, "dpr": 99}
    assert protocol._parse_shorts(shorts).window is None  # implausible zoom: ignored


def _window(qtbot) -> MainWindow:  # type: ignore[no-untyped-def]
    window = MainWindow(
        AppSettings(), camera_factory=camera_factory(), tracker_factory=None,
        services=offline_services(),
    )  # fmt: skip
    qtbot.addWidget(window)
    window.resize(760, 800)
    window.move(0, 0)  # the app on the left half
    window.show()
    return window


def test_gaze_on_a_short_in_a_half_screen_browser_is_mapped_and_accumulated(qtbot) -> None:
    window = _window(qtbot)
    gaze = window.gaze_ui
    gaze.layer.view = "point_heatmap"
    status = SimpleNamespace(
        preview_short=None,
        browser_short="abc123",
        browser_video=(
            (200.0, 40.0, 360.0, 640.0),
            (768.0, 0.0, 768.0, 824.0, 752.0, 736.0, 1.0),
        ),
    )
    gaze.on_status(status)
    # Logical screen dpr of the test screen may not be 1; the extension's dpr follows it.
    rect = gaze._target()[2]
    centre = (rect[0] + rect[2] * 0.5, rect[1] + rect[3] * 0.25)
    for i in range(20):
        t = 1.0 + i / 15
        gaze._show(GazeSample(State.TRACKING, t, point=centre, raw_point=centre), t)
    assert gaze.target == "browser"
    assert gaze.video_point is not None and gaze.video_point.inside
    assert gaze.video_point.u == pytest.approx(0.5, abs=0.02)
    assert gaze.video_point.v == pytest.approx(0.25, abs=0.02)
    assert gaze.layer.heat_local.total_s > 0  # accumulated without the live preview
    assert "mapped to browser" in gaze.diagnostics()


def test_without_a_browser_short_the_reason_is_visible_in_diagnostics(qtbot) -> None:
    window = _window(qtbot)
    gaze = window.gaze_ui
    gaze.on_status(SimpleNamespace(preview_short=None, browser_short=None, browser_video=None))
    gaze._show(GazeSample(State.TRACKING, 1.0, point=(900.0, 300.0), raw_point=(900, 300)), 1.0)
    assert gaze.target == "none" and gaze.video_point is None
    assert "mapped to none 1" in gaze.diagnostics()
