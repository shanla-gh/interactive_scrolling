"""Defect (found in the Brief 016A architecture audit): hiding the Broadcast overlay switched
person segmentation off even while Doomscroll Studio was sharing the webcam with the background
removed. Two features called ``set_enabled`` on the same worker; the overlay's hide event and
settings change disabled it unconditionally, so the background-removed share stopped sending
frames (fail-safe: frames without a mask are skipped, never sent unmasked). Fix: both declare
themselves as consumers of the CVE segmentation module, which runs while any consumer needs it.
"""

from __future__ import annotations

from dataclasses import replace

from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.integrations.studio.media import ShareMode
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from tests.helpers import camera_factory
from tests.integration.test_ui_modes import FakeSegmenter


def test_overlay_hide_keeps_segmentation_for_studio_sharing(qtbot) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=None,
        services=offline_services(),
        segmenter_factory=FakeSegmenter,
    )
    qtbot.addWidget(window)
    segmenter = window.segmenter
    assert segmenter is not None
    window.studio.set_share_mode(ShareMode.BACKGROUND_REMOVED)
    assert segmenter.enabled
    creator = window.creator
    creator.apply_settings(replace(creator.settings, transparent_background=True))
    creator.show()
    creator.hide()
    assert segmenter.enabled, "the Studio share still needs the person mask"
    assert window.cve.consumers("segmentation") == ("studio sharing",)
    window.studio.set_share_mode(ShareMode.CAMERA)
    assert not segmenter.enabled
