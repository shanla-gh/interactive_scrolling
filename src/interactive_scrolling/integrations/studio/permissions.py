"""Future Watch Studio and Dual Feed rules (Brief 012, M89): architecture preparation only.

Nothing here is wired to a user interface or a network message yet; it fixes the
Director-approved rules as one authoritative, tested function each, so that the future
session controller enforces them (hidden buttons are not a permission system).

* Feeds are identified by ``FeedId`` (owner participant + source number). A gesture targets one
  explicit feed; there is no "all feeds" target.
* Queue permissions (CP 89.3) and the Watch Studio gesture mappings (CP 89.4).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from interactive_scrolling.gestures.types import GestureType

G = GestureType


class Role(Enum):
    HOST = "host"
    GUEST = "guest"


@dataclass(frozen=True)
class FeedId:
    owner: str
    """Participant name of the feed's owner (who shares the source)."""
    source: int = 0


@dataclass
class Grants:
    """What the Host has allowed the Guest (all off by default)."""

    playback: bool = False
    """Play / pause, seek, skip and return to an eligible video."""
    manage_queue: bool = False
    """Remove other participants' pending entries and reorder the queue."""


@dataclass(frozen=True)
class QueueEntry:
    video: str
    added_by: str
    pending: bool = True


@dataclass
class QueueRules:
    host: str
    grants: Grants = field(default_factory=Grants)

    def role(self, actor: str) -> Role:
        return Role.HOST if actor == self.host else Role.GUEST

    def can_add(self, actor: str) -> bool:
        return True  # both participants add videos

    def can_remove(self, actor: str, entry: QueueEntry) -> bool:
        if not entry.pending:
            return False
        if entry.added_by == actor:
            return True  # everyone removes their own pending entries
        return self.role(actor) is Role.HOST or self.grants.manage_queue

    def can_reorder(self, actor: str) -> bool:
        return self.role(actor) is Role.HOST or self.grants.manage_queue

    def can_control_playback(self, actor: str) -> bool:
        return self.role(actor) is Role.HOST or self.grants.playback

    def can_manage_permissions(self, actor: str) -> bool:
        return self.role(actor) is Role.HOST


class WatchAction(Enum):
    NONE = "disabled"
    FORWARD_10 = "forward 10 s"
    BACK_10 = "back 10 s"
    TOGGLE = "play / pause"
    NEXT_QUEUED = "next queued video"
    PREVIOUS = "previous video"


SINGLE_VIDEO = {
    G.INDEX_SWIPE_UP: WatchAction.NONE,
    G.INDEX_SWIPE_DOWN: WatchAction.NONE,
    G.INDEX_SWIPE_RIGHT: WatchAction.FORWARD_10,
    G.INDEX_SWIPE_LEFT: WatchAction.BACK_10,
    G.STOP_GESTURE: WatchAction.TOGGLE,
    G.HALF_HEART: WatchAction.NONE,
}
QUEUE = {
    **SINGLE_VIDEO,
    G.INDEX_SWIPE_UP: WatchAction.NEXT_QUEUED,
    G.INDEX_SWIPE_DOWN: WatchAction.PREVIOUS,
}


def watch_action(gesture: GestureType, queue_mode: bool, has_next: bool) -> WatchAction:
    """The approved Watch Studio mapping. Without another queued video, Queue Mode behaves like
    Single Video Mode for "next" (the queue never opens suggested content)."""
    if not queue_mode:
        return SINGLE_VIDEO.get(gesture, WatchAction.NONE)
    action = QUEUE.get(gesture, WatchAction.NONE)
    if action is WatchAction.NEXT_QUEUED and not has_next:
        return SINGLE_VIDEO[gesture]
    return action


def gesture_target(feeds: list[FeedId], selected: FeedId | None) -> FeedId | None:
    """Dual Feed: a gesture acts on exactly one explicitly selected feed, or on none."""
    if selected is not None and selected in feeds:
        return selected
    return feeds[0] if len(feeds) == 1 else None
