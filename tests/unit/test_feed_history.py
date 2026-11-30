"""Brief 015.2 (M142): previous / next previews."""

from __future__ import annotations

from PySide6.QtGui import QColor, QImage

from interactive_scrolling.integrations.youtube.feed_history import MAX_SHORTS, FeedHistory


def test_previous_is_the_short_watched_before_and_next_only_after_going_back() -> None:
    h = FeedHistory()
    for vid in ("a", "b", "c"):
        h.moved_to(vid)
        h.remember(vid, f"frame-{vid}")
    assert h.previous() == "frame-b" and h.next() is None  # never a guessed next Short
    assert h.moved_to("b") == "previous"
    assert h.previous() == "frame-a" and h.next() == "frame-c"
    assert h.moved_to("c") == "next"
    h.moved_to("b")
    assert h.moved_to("x") == "new"  # a different Short: the forward history is gone
    assert h.next() is None and h.previous() == "frame-b"


def test_unknown_frames_are_omitted_and_history_is_bounded() -> None:
    h = FeedHistory()
    h.moved_to("a")
    h.moved_to("b")
    assert h.previous() is None  # "a" was never shown: no preview
    for i in range(MAX_SHORTS + 10):
        h.moved_to(f"v{i}")
        h.remember(f"v{i}", i)
    assert len(h.ids) <= MAX_SHORTS and len(h._frames) <= MAX_SHORTS


def test_strips_take_room_without_distorting_the_short(qtbot) -> None:  # type: ignore[no-untyped-def]
    from interactive_scrolling.ui.preview_view import SHORTS_ASPECT, PreviewView

    view = PreviewView(None)
    qtbot.addWidget(view)
    view.resize(600, 900)
    alone = view.frame_rect()
    img = QImage(90, 160, QImage.Format.Format_RGB32)
    img.fill(QColor("#336699"))
    view.image = img
    view.set_neighbours(img, img)
    rect = view.frame_rect()
    assert abs(rect.width() / rect.height() - SHORTS_ASPECT) < 0.01  # still 9:16
    assert rect.height() < alone.height()
    assert rect.height() / (rect.height() * (1 + 2 * PreviewView.STRIP)) > 0.8  # dominant
    assert rect.top() >= rect.height() * PreviewView.STRIP - 1
    view.image = None
    assert view.frame_rect() == alone  # no live picture: no strips
