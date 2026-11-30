"""Auto Scroll (Brief 015.2, M141): move to the next Short after the current one played through.

How a Short "finishes" was measured on youtube.com (``scripts/probe_shorts_playback_0152.py``):
Shorts never end - the video loops - so the browser extension counts a wrap from the last second
to the start of the same Short as one completed play-through (``ShortsTab.loops``). Auto Scroll
advances once per completed play-through. It is not a timer: a paused, buffering or slowed-down
Short simply has not finished yet.

Rules:
* off by default and never switched on automatically; the state is always visible;
* emergency disable switches it off, and it stays off until the user switches it on again;
* never advances past an advertisement (the user decides about ads);
* one request per completed Short and at most one every ``MIN_INTERVAL_S``; after
  ``MAX_FAILURES`` failed moves in a row (end of the feed, no browser) it switches itself off
  and says why - no navigation loop;
* in a Doomscroll Together session only the feed owner (the Host, or solo) may use it.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from interactive_scrolling.actions.registry import ActionOutcome
from interactive_scrolling.actions.types import ActionResult, ActionStatus, ActionType

MIN_INTERVAL_S = 2.0
MAX_FAILURES = 2


class AutoScroll:
    def __init__(
        self,
        request: Callable[[ActionType, str], bool],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._request = request
        self._clock = clock
        self._lock = threading.Lock()
        self.enabled = False
        self.message = "Auto Scroll is off."
        self.allowed = True
        """False for a Guest: the Host's browser plays the feed."""
        self._video: str | None = None
        self._base = 0
        self._pending = False
        self._last_request = -1e9
        self._failures = 0
        self.advances = 0
        self._listeners: list[Callable[[], None]] = []

    def add_listener(self, listener: Callable[[], None]) -> None:
        self._listeners.append(listener)

    def _changed(self) -> None:
        for listener in list(self._listeners):
            listener()

    # ------------------------------------------------------------------ switches

    def set_enabled(self, on: bool, source: str = "button") -> ActionResult:
        """The user's switch (button, Settings or a gesture mapped to it)."""
        with self._lock:
            if on and not self.allowed:
                return ActionResult(
                    ActionStatus.REJECTED, "only the feed owner can use Auto Scroll"
                )
            if on == self.enabled:
                return ActionResult(ActionStatus.NO_CHANGE, "", "on" if on else "off")
            self.enabled = on
            self._failures = 0
            self._pending = False
            self._video = None  # the Short playing now counts from its next completion
            self.message = (
                "Auto Scroll is on: the next Short follows when this one has played through."
                if on
                else "Auto Scroll is off."
            )
        self._changed()
        return ActionResult(ActionStatus.SUCCEEDED, "", "on" if on else "off")

    def toggle(self, source: str = "button") -> ActionResult:
        if source == "guest":
            return ActionResult(
                ActionStatus.REJECTED, "a guest cannot switch the Host's Auto Scroll"
            )
        return self.set_enabled(not self.enabled, source)

    def emergency_off(self, reason: str) -> None:
        with self._lock:
            if not self.enabled:
                return
            self.enabled = False
            self.message = f"Auto Scroll stopped ({reason}). Switch it on again when you want it."
        self._changed()

    def set_allowed(self, allowed: bool) -> None:
        """Session role changed (Guest: not allowed)."""
        if allowed == self.allowed:
            return
        self.allowed = allowed
        if not allowed:
            self.emergency_off("your friend's browser plays the feed")

    # ------------------------------------------------------------------ observation

    def observe(
        self, video_id: str | None, loops: int, paused: bool | None, ad: bool | None
    ) -> bool:
        """The Short the commands go to (UI thread, on every status refresh). Returns True when
        it asked for the next Short."""
        with self._lock:
            if video_id != self._video:
                # A new Short (also after our own move): its completions count from now.
                self._video = video_id
                self._base = loops
                self._pending = False
                return False
            if not self.enabled or video_id is None or ad or self._pending:
                self._base = max(self._base, loops) if ad else self._base
                return False
            if loops <= self._base or paused:
                return False
            now = self._clock()
            if now - self._last_request < MIN_INTERVAL_S:
                return False
            self._pending = True
            self._last_request = now
            self._base = loops
        if not self._request(ActionType.NEXT_SHORT, "auto"):
            with self._lock:
                self._pending = False
            return False
        return True

    def on_outcome(self, outcome: ActionOutcome) -> None:
        """Results of our own requests: too many failures switch Auto Scroll off."""
        if outcome.source != "auto" or outcome.action is not ActionType.NEXT_SHORT:
            return
        stop = False
        with self._lock:
            if outcome.succeeded:
                self._failures = 0
                self.advances += 1
                return
            self._pending = False
            self._failures += 1
            if self._failures >= MAX_FAILURES and self.enabled:
                self.enabled = False
                reason = outcome.reason or outcome.status.value
                self.message = f"Auto Scroll stopped: the next Short could not open ({reason})."
                stop = True
        if stop:
            self._changed()
