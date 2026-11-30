"""Brief 015 (CP 130.1): research recording of a live session in the real window.

Consent is required for each recording and never kept; the recording shows a REC sign, holds
every processed frame with the engine's output, the control modes and the dispatched actions,
stops when the camera stops, and is registered as development data.
"""

from __future__ import annotations

from dataclasses import replace

from interactive_scrolling.config.settings import AppSettings, ResearchSettings
from interactive_scrolling.research.dataset import Dataset
from interactive_scrolling.research.replay import RecordingReader
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from tests.helpers import ScriptedTracker, camera_factory


def test_live_research_recording_in_the_window(qtbot, tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("interactive_scrolling.research.recorder.MIN_FREE_GB", 0.0)
    services = offline_services()
    services.user_settings = replace(
        services.user_settings, research=ResearchSettings(folder=str(tmp_path), max_minutes=10)
    )
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=lambda: ScriptedTracker(),
        services=services,
    )
    qtbot.addWidget(window)
    window.show()
    assert window.start_research_recording(True) == "Start the camera first."
    window.start_camera()
    qtbot.waitUntil(lambda: window._camera_state.value == "running", timeout=10_000)

    # The Privacy page: no consent, no start; consent is cleared after one use.
    settings = window.settings_window
    settings.refresh_research()
    assert not settings.research_button.isEnabled()
    assert window.start_research_recording(False) is not None
    assert not window.research.active and not list(tmp_path.iterdir())
    settings.research_consent.setChecked(True)
    assert settings.research_button.isEnabled()
    settings.research_conditions.setText("test conditions")
    settings._toggle_research()
    assert window.research.active and window.research_label.isVisibleTo(window)
    assert not settings.research_consent.isChecked()
    assert settings.research_button.text() == "Stop research recording"

    qtbot.waitUntil(lambda: window.research._recorder.stats.written >= 20, timeout=10_000)
    window.research.mark("missed")
    window.stop_camera()  # stops the recording with it
    qtbot.waitUntil(lambda: not window.research.active, timeout=10_000)
    assert not window.research_label.isVisibleTo(window)
    result = window.research.last_result
    assert result["reason"] == "camera stopped" and result["frames_written"] >= 20

    reader = RecordingReader(window.research.last_dir)
    check = reader.verify()
    assert check["ok"], check["problems"]
    kinds = [e["kind"] for e in reader.events]
    assert kinds[0] == "protocol" and "mode" in kinds and "marker" in kinds
    assert reader.events[0]["conditions"] == "test conditions"
    assert reader.meta["consent"]["video"] is True
    entry = Dataset(tmp_path).recordings[window.research.last_dir.name]
    assert entry["role"] == "development"
    reader.close()
