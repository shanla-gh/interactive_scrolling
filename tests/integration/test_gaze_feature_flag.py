"""Brief 013 (CP 100.5): a build without gaze hides and runs none of it; development keeps it."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from interactive_scrolling import product
from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from tests.helpers import camera_factory


@pytest.fixture
def no_gaze(monkeypatch):  # type: ignore[no-untyped-def]
    monkeypatch.setenv(product.GAZE_ENV, "0")
    yield
    monkeypatch.delenv(product.GAZE_ENV)


def _window(qtbot, services=None) -> MainWindow:  # type: ignore[no-untyped-def]
    window = MainWindow(
        AppSettings(), camera_factory=camera_factory(), tracker_factory=None,
        services=services or offline_services(), face_factory=lambda: object(),
    )  # fmt: skip
    qtbot.addWidget(window)
    window.show()
    return window


def test_flags_file_and_environment(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv(product.GAZE_ENV, raising=False)
    flags = tmp_path / product.FLAGS_FILE
    flags.write_text(json.dumps({"gaze": False}), encoding="utf-8")
    monkeypatch.setattr(product, "_flags_paths", lambda: [flags])
    product.reset_cache()
    try:
        assert not product.gaze_available()
        monkeypatch.setenv(product.GAZE_ENV, "1")
        assert product.gaze_available()  # an explicit override wins
    finally:
        product.reset_cache()


def test_development_build_keeps_gaze(qtbot, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.delenv(product.GAZE_ENV, raising=False)
    window = _window(qtbot)
    window.open_settings("eyes")
    page = window.settings_window.pages["eyes"]
    label, _ = page.sections["Where you look on the screen"]
    assert label.isVisibleTo(page.content)


def test_public_build_hides_and_runs_no_gaze(qtbot, no_gaze) -> None:  # type: ignore[no-untyped-def]
    services = offline_services()
    services.update_settings(
        effects=replace(services.user_settings.effects, gaze_view="point_heatmap", gaze_share=True)
    )
    window = _window(qtbot, services)
    gaze = window.gaze_ui
    assert not gaze.wanted and not gaze.engine.enabled
    assert gaze.layer.view == "off"
    assert gaze.calibration is None  # a saved calibration is not even read
    assert not window.calibrate_gaze()
    assert not window.check_gaze_accuracy()
    window.open_settings("eyes")
    page = window.settings_window.pages["eyes"]
    for title in ("Where you look on the screen", "On the Short", "Doomscroll Together"):
        label, _ = page.sections[title]
        assert not label.isVisibleTo(page.content)
    tracking, _ = page.sections["Tracking"]
    assert tracking.isVisibleTo(page.content)  # eye analytics and overlay stay
    # A host never shares or accepts gaze consent in such a build.
    window.services.host_coop("Host", 0, "127.0.0.1")
    try:
        assert not window.services._coop_host.gaze.host_consent  # type: ignore[attr-defined]
    finally:
        window.services.end_coop()
