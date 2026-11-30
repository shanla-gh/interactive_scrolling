"""Gesture routing per workspace (Brief 015.2, M144).

Lives in ``watch`` rather than ``actions``: it joins the action types with the approved Brief 012
Watch tables in ``integrations.studio.permissions``, and the ``actions`` layer must not depend
on ``integrations`` (``tests/unit/test_architecture.py``).
"""

from __future__ import annotations

from interactive_scrolling.actions.types import ActionType


def mapping_for(workspace: str, user_mapping: dict, watch_mode: str = "queue") -> dict:
    """The gesture -> action mapping of a workspace. Doomscroll uses the user's mapping; Watch
    uses the approved fixed routing (Brief 012 ``studio.permissions`` tables, the single source:
    no recognition change, only another meaning)."""
    from interactive_scrolling.integrations.studio.permissions import (
        QUEUE,
        SINGLE_VIDEO,
        WatchAction,
    )

    if workspace != "watch":
        return dict(user_mapping)
    meaning = {
        WatchAction.NONE: ActionType.NONE,
        WatchAction.FORWARD_10: ActionType.WATCH_SEEK_FORWARD,
        WatchAction.BACK_10: ActionType.WATCH_SEEK_BACK,
        WatchAction.TOGGLE: ActionType.WATCH_TOGGLE_PLAYBACK,
        WatchAction.NEXT_QUEUED: ActionType.WATCH_NEXT,
        WatchAction.PREVIOUS: ActionType.WATCH_PREVIOUS,
    }
    table = QUEUE if watch_mode == "queue" else SINGLE_VIDEO
    return {gesture: meaning[action] for gesture, action in table.items()}
