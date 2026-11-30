"""Brief 015 (M134, CP 134.6): searchable Settings; every result leads to its control."""

from __future__ import annotations

from interactive_scrolling.config.settings import AppSettings
from interactive_scrolling.services import offline_services
from interactive_scrolling.ui.main_window import MainWindow
from interactive_scrolling.ui.settings_search import build_index, search
from interactive_scrolling.ui.settings_window import CATEGORIES
from tests.helpers import ScriptedTracker, camera_factory


def _settings(qtbot):  # type: ignore[no-untyped-def]
    window = MainWindow(
        AppSettings(),
        camera_factory=camera_factory(),
        tracker_factory=lambda: ScriptedTracker(),
        services=offline_services(),
    )
    qtbot.addWidget(window)
    settings = window.settings_window
    settings.open_page("general")
    return window, settings


def test_every_result_is_a_visible_control_on_its_own_page(qtbot) -> None:  # type: ignore[no-untyped-def]
    _window, settings = _settings(qtbot)
    titles = {c: t for c, t, _k in CATEGORIES}
    index = build_index(settings.categories, titles)
    assert len(index) > 150
    for query in ("on", "camera", "voice", "show", "gaze", "speed", "theme"):
        for hit in search(index, query, limit=500):
            page = settings.categories[hit.page]
            assert hit.widget is page or page.isAncestorOf(hit.widget), (query, hit.text)
            assert hit.widget is page or hit.widget.isVisibleTo(page), (query, hit.text)


def test_searching_opens_the_page_and_marks_the_control(qtbot) -> None:  # type: ignore[no-untyped-def]
    _window, settings = _settings(qtbot)
    settings.search.setText("preview quality")
    assert settings.results.isVisible() and not settings.nav.isVisible()
    first = settings._hits[0]
    assert first.page == "advanced_category" and "Preview quality" in first.text
    settings._open_result(0)
    assert settings.current_key == "browser"
    assert first.widget is settings.preview_quality  # the label leads to its combo box
    assert first.widget.property("searchHit") is True
    qtbot.waitUntil(lambda: first.widget.property("searchHit") is False, timeout=3000)
    settings.search.setText("research recording")
    assert any(h.page == "advanced_category" for h in settings._hits)
    settings.search.setText("zzzz-nothing")
    assert settings._hits == [] and settings.results.count() == 1
    settings.search.clear()
    assert settings.nav.isVisible() and not settings.results.isVisible()
