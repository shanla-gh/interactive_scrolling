"""Brief 015 (M124): playback speed through the real extension in Microsoft Edge.

In a module of its own, so it runs in its own browser: sharing one browser with the tab and
window tests made it (and them) depend on the order of the tests.
"""

from __future__ import annotations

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
