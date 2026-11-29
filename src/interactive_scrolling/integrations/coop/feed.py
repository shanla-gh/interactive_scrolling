"""Shared Feed state (Brief 013, M97): host-authoritative playback over Doomscroll Together.

The Host's browser plays the Shorts feed; with the Host's agreement the session tells the
Guest *which* Short is playing, whether it is paused and its position. The Guest's app plays
the same video **from YouTube** in the official embedded player. No picture or sound is
retransmitted - YouTube's terms forbid that - only these few values travel.

Message (signed like every session message, Host -> Guest only)::

    {"type": "feed", "rev": 12, "video": "abcdefghijk" | null, "paused": false, "t": 3.4}

``rev`` grows with every change the Host sends, so a delayed message never overrides a newer
one; ``video`` is null when the Host stops sharing or shows no Short; ``t`` is the Host's
playback position (seconds, -1 when unknown).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
MAX_POSITION_S = 24 * 3600.0
HEARTBEAT_S = 2.0
"""The Host repeats the current state at least this often (positions drift, messages can be
lost on reconnect)."""


class FeedError(ValueError):
    pass


@dataclass(frozen=True)
class FeedState:
    rev: int
    video: str | None
    paused: bool
    t: float
    """Host position in seconds, -1 when unknown."""
    received: float = 0.0
    """Guest clock (seconds) when it arrived."""

    def expected_position(self, now: float) -> float | None:
        """Where the Host's video should be now (playing: advanced by the time since)."""
        if self.t < 0:
            return None
        return self.t if self.paused else self.t + max(0.0, now - self.received)


def payload(rev: int, video: str | None, paused: bool, t: float | None) -> dict[str, Any]:
    if video is not None and not VIDEO_ID.match(video):
        raise FeedError("invalid video id")
    position = -1.0 if t is None else round(max(0.0, min(float(t), MAX_POSITION_S)), 2)
    return {"type": "feed", "rev": rev, "video": video, "paused": bool(paused), "t": position}


def parse(data: dict[str, Any], last_rev: int, now: float) -> FeedState | None:
    """A validated feed message, or ``None`` when it is older than the last one."""
    rev, video, paused, t = data.get("rev"), data.get("video"), data.get("paused"), data.get("t")
    if isinstance(rev, bool) or not isinstance(rev, int) or rev < 0:
        raise FeedError("bad revision")
    if video is not None and (not isinstance(video, str) or not VIDEO_ID.match(video)):
        raise FeedError("bad video id")
    if not isinstance(paused, bool):
        raise FeedError("bad paused flag")
    if isinstance(t, bool) or not isinstance(t, int | float) or not -1 <= t <= MAX_POSITION_S:
        raise FeedError("bad position")
    if rev <= last_rev:
        return None
    return FeedState(rev, video, paused, float(t), now)
