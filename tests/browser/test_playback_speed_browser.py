"""Brief 015 (M124): playback speed through the real extension in Microsoft Edge.

In a module of its own, so it runs in its own browser: sharing one browser with the tab and
window tests made it (and them) depend on the order of the tests.
"""

from __future__ import annotations

import time
import uuid

import pytest

from interactive_scrolling.actions.types import ActionStatus
from tests.browser.test_extension_end_to_end import open_short, stack  # noqa: F401 - fixture
from tests.helpers import wait_until

pytestmark = pytest.mark.browser


def test_playback_speed_is_set_and_read_back(stack) -> None:  # noqa: F811
    """Brief 015 (M124): one of YouTube's own speeds, on the active Short; the result and the
    reported state carry the rate read back from the video element."""
    from interactive_scrolling.integrations.youtube.protocol import ProtocolError

    _, _, controller, page = stack
    open_short(page, controller, "?signed_in=1&media=file")
    page.wait_for("document.querySelector('#shorts-player video').readyState >= 2")
    result = controller.set_playback_rate(1.5, uuid.uuid4().hex)
    assert result.status is ActionStatus.SUCCEEDED and result.detail == "1.5x", result
    assert page.eval("document.querySelector('#shorts-player video').playbackRate") == 1.5
    assert wait_until(lambda: controller.status().rate == 1.5)
    again = controller.set_playback_rate(1.5, uuid.uuid4().hex)
    assert again.status is ActionStatus.NO_CHANGE
    with pytest.raises(ProtocolError):  # never requested: not one of YouTube's speeds
        controller.set_playback_rate(3.0, uuid.uuid4().hex)
    back = controller.set_playback_rate(1.0, uuid.uuid4().hex)
    assert back.status is ActionStatus.SUCCEEDED and back.detail == "1x"


def test_each_play_through_of_a_looping_short_is_counted(stack) -> None:  # noqa: F811
    """Brief 015.2 (Auto Scroll): Shorts loop instead of ending; the page counts a wrap from
    the last second to the start of the same Short (the fixture's file loops every 2 s)."""
    from interactive_scrolling.actions.types import ActionType

    _, _, controller, page = stack
    open_short(page, controller, "?signed_in=1&media=file")
    assert wait_until(lambda: controller.status().loops >= 2, timeout_s=10), controller.status()
    status = controller.status()
    assert status.duration == 2.0 and status.ad is False
    paused = controller.execute(ActionType.TOGGLE_PLAYBACK, uuid.uuid4().hex, 2.0)
    assert paused.detail == "paused"
    loops = controller.status().loops
    time.sleep(3)
    assert controller.status().loops == loops  # a paused Short does not finish
    controller.execute(ActionType.TOGGLE_PLAYBACK, uuid.uuid4().hex, 2.0)


def test_refresh_reloads_the_page_and_confirms_the_short_again(stack) -> None:  # noqa: F811
    from interactive_scrolling.actions.types import ActionType

    _, _, controller, page = stack
    open_short(page, controller, "?signed_in=1&media=file")
    page.eval("window.__marker = 42")
    result = controller.execute(ActionType.REFRESH_FEED, uuid.uuid4().hex, 12.0)
    assert result.status is ActionStatus.SUCCEEDED, result
    assert page.eval("window.__marker === undefined")  # the page really reloaded
    assert wait_until(lambda: controller.status().ready, timeout_s=5)


def test_speed_toggle_switches_between_normal_and_one_and_a_half(stack) -> None:  # noqa: F811
    from interactive_scrolling.actions.types import ActionType

    _, _, controller, page = stack
    open_short(page, controller, "?signed_in=1&media=file")
    page.wait_for("document.querySelector('#shorts-player video').readyState >= 2")
    first = controller.execute(ActionType.TOGGLE_SPEED, uuid.uuid4().hex, 3.0)
    assert first.status is ActionStatus.SUCCEEDED and first.detail == "1.5x", first
    assert wait_until(lambda: controller.status().rate == 1.5)
    second = controller.execute(ActionType.TOGGLE_SPEED, uuid.uuid4().hex, 3.0)
    assert second.detail == "1x"
