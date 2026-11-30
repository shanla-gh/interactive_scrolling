"""Browser controller: YouTube Shorts and tab navigation through the companion extension.

Shorts target policy (deterministic)
------------------------------------
A browser connection is a candidate when its latest context (at most ``CONTEXT_MAX_AGE_S``
old) reports that the active tab of its last focused window is a YouTube Shorts page that is
visible and shows a video. With several candidates (e.g. Chrome and Edge both showing Shorts)
the one whose window was focused most recently is chosen; if that is undecidable the action is
rejected. A command is sent to exactly one tab and carries the expected video id, so it is
rejected if the user scrolled in the meantime.

Transient states
----------------
Right after a navigation the page briefly reports no Short (single-page transition) and the new
Short then loads for a few hundred milliseconds. These states are reported as *transient*
(``ControllerCheck.transient``) while a Shorts page was seen less than ``SHORTS_GRACE_S`` ago, so
the dispatcher can wait briefly for the new Short instead of rejecting a quick repeated
gesture (the page itself also waits, bounded, for a loading Short before clicking). At the
first Short the page reports that no previous Short exists and "previous" is refused
immediately.

Tab target policy
-----------------
Tab navigation does not need a Shorts page (the user must be able to leave Shorts and come
back), but it does need the supported browser to be the *active application*: a connection is
a candidate only if its context reports that one of its normal windows has the operating
system focus. The extension then moves to the neighbouring tab of that focused window only
(never another window, never another application, no wrap-around at the first or last tab)
and confirms the newly active tab.

Preview control (live preview, protocol 3)
------------------------------------------
While the user shows a Shorts tab in the app's live preview (started by the user in the
extension popup on that tab) **and** an Interactive Scrolling window is the active window, the
Shorts commands go to that one authorized tab, addressed by its tab id; the extension refuses
any other id and rechecks that the tab still shows the expected Short. Outside this condition
the ordinary policy above applies unchanged. Tab switching never uses the preview path: it
still needs the browser to be the active window. Stopping the preview revokes the target.
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
from collections.abc import Callable
from dataclasses import dataclass

from interactive_scrolling.actions.types import (
    SHORTS_ACTIONS,
    TAB_ACTIONS,
    ActionResult,
    ActionStatus,
    ActionType,
    ControllerCheck,
)
from interactive_scrolling.core.timing import NS_PER_S, Clock, now_ns
from interactive_scrolling.integrations.youtube.bridge import BridgeServer, ClientInfo
from interactive_scrolling.integrations.youtube.protocol import CommandResult, ShortsTab

log = logging.getLogger(__name__)

CONTEXT_MAX_AGE_S = 5.0
PLAYBACK_RESULT_S = 2.0
"""Without a play / pause counter (extensions before protocol 4): a confirmed playback result
counts as newer than the browser's state report for this long."""
SHORTS_GRACE_S = 1.5
"""A Shorts page seen this recently makes its absence or loading state transient."""
_OUTCOMES = {
    "succeeded": ActionStatus.SUCCEEDED,
    "no_change": ActionStatus.NO_CHANGE,
    "rejected": ActionStatus.REJECTED,
    "failed": ActionStatus.FAILED,
    "unknown": ActionStatus.UNKNOWN,
}


@dataclass(frozen=True, slots=True)
class YouTubeStatus:
    listening: bool
    bridge_error: str | None
    connections: int
    browsers: tuple[str, ...]
    ready: bool
    reason: str
    target_browser: str | None = None
    signed_in: bool | None = None
    paused: bool | None = None
    liked: bool | None = None
    browser_focused: bool | None = None
    """Whether the target browser has the operating-system focus."""
    preview: bool = False
    """A live preview of a Shorts tab is authorized (started by the user in the browser)."""
    via_preview: bool = False
    """Shorts commands currently go to the previewed tab (the app is the active window)."""
    preview_short: str | None = None
    browser_video: tuple | None = None
    """Brief 013: (video rectangle in viewport CSS px, window geometry) of the Shorts tab the
    commands go to, for mapping the user's gaze onto a Short watched in the browser."""
    feed: tuple[str, bool | None, float | None] | None = None
    """Brief 013 (Shared Feed, Host): (video id, paused, position) of the Short the commands go
    to. In memory only: sent to an approved Guest only when the Host shares the feed."""
    browser_short: str | None = None
    """Brief 013: a short salted hash of that Short (heatmap resets); never the video id."""
    rate: float | None = None
    """Brief 015: the playback rate the page reports for that Short (read back)."""
    loops: int = 0
    """Brief 015.2: completed play-throughs of that Short (Auto Scroll)."""
    ad: bool | None = None
    duration: float | None = None
    """Brief 011: a short hash of the Short shown in the live preview (changes when the browser
    reports another Short). Never the video id itself; not logged or exported."""

    @property
    def actively_scrolling(self) -> bool:
        """A loaded Short is playing in front of the user: in the focused browser or in the
        app's live preview while the app is the active window (see wellbeing.sessions)."""
        in_front = self.browser_focused is True or self.via_preview
        return self.ready and in_front and self.paused is False


@dataclass(frozen=True, slots=True)
class _Target:
    client: ClientInfo
    shorts: ShortsTab
    tab_id: int | None = None
    """Set when the command is addressed to the authorized preview tab."""


class YouTubeShortsController:
    def __init__(
        self,
        bridge: BridgeServer,
        on_shorts_session: Callable[[bool], None] | None = None,
        clock: Clock = now_ns,
    ) -> None:
        self.bridge = bridge
        self._clock = clock
        self._on_shorts_session = on_shorts_session
        self._session_active = False
        self._session_lock = threading.Lock()
        self._shorts_seen_ns: int | None = None
        self.app_in_front = False
        """Set by the UI: an Interactive Scrolling window is the active window. Together with
        an authorized live preview it routes Shorts commands to the previewed tab."""
        self._arriving: tuple[str, str, int] | None = None
        self._playback: tuple[str, str, bool, int | None, int] | None = None
        """(client id, video id, paused, page play/pause counter, time) of the last confirmed
        playback command."""
        """(client id, video id, time) of the Short a confirmed navigation moved to, until the
        browser reports it."""

    # ------------------------------------------------------------------ target selection

    def _target(self, action: ActionType | None = None) -> tuple[_Target | None, str]:
        target, reason, _ = self._shorts_target(action)
        return target, reason

    def _recently_seen(self, now: int) -> bool:
        seen = self._shorts_seen_ns
        return seen is not None and now - seen <= int(SHORTS_GRACE_S * NS_PER_S)

    def _candidates(
        self, fresh: list[ClientInfo]
    ) -> tuple[list[tuple[ClientInfo, ShortsTab | None, int | None]], bool]:
        """(client, Shorts state, preview tab id) candidates, and whether they come from the
        authorized live preview."""
        if self.app_in_front:
            previews = [c for c in fresh if c.context.preview is not None]  # type: ignore[union-attr]
            if previews:
                previews.sort(key=lambda c: c.context.focus_ts, reverse=True)  # type: ignore[union-attr]
                client = previews[0]
                tab = client.context.preview  # type: ignore[union-attr]
                return [(client, tab.shorts, tab.tab_id)], True
        return [(c, c.context.shorts, None) for c in fresh], False  # type: ignore[union-attr]

    def _shorts_target(self, action: ActionType | None) -> tuple[_Target | None, str, bool]:
        """(target, refusal reason, whether the refusal is transient)."""
        if not self.bridge.listening:
            return None, self.bridge.error or "browser bridge not running", False
        clients = self.bridge.clients()
        if not clients:
            return None, "browser extension not connected", False
        now = self._clock()
        recent = self._recently_seen(now)
        max_age = int(CONTEXT_MAX_AGE_S * NS_PER_S)
        fresh = [
            c
            for c in clients
            if c.context is not None and c.context_ns is not None and now - c.context_ns <= max_age
        ]
        if not fresh:
            return None, "waiting for the browser to report its state", recent
        candidates, via_preview = self._candidates(fresh)
        with_shorts = [(c, s, t) for c, s, t in candidates if s is not None]
        if not with_shorts:
            if recent:
                return None, "the Short is changing", True
            if via_preview:
                return None, "the previewed tab is not showing a YouTube Short", False
            return None, "no YouTube Shorts tab is active in the browser", False
        ready = [(c, s, t) for c, s, t in with_shorts if s.visible and s.has_video]
        if not ready:
            return None, "the Shorts tab is not visible or has no video", recent
        self._shorts_seen_ns = now
        loaded = [(c, s, t) for c, s, t in ready if s.video_ready is not False]
        if not loaded:
            return None, "the Short is still loading", True
        ready = loaded
        ready.sort(key=lambda item: item[0].context.focus_ts, reverse=True)  # type: ignore[union-attr]
        if len(ready) > 1 and ready[0][0].context.focus_ts == ready[1][0].context.focus_ts:  # type: ignore[union-attr]
            return None, "several browsers show Shorts; click the one to control", False
        client, shorts, tab_id = ready[0]
        arriving = self._arriving
        if arriving is not None:
            client_id, video_id, since = arriving
            if client.client_id != client_id or shorts.video_id == video_id:
                self._arriving = None
            elif now - since <= int(SHORTS_GRACE_S * NS_PER_S):
                # The page moved on but its report has not arrived yet: a command now would
                # carry the previous Short's id and be refused by the page.
                return None, "the Short is changing", True
            else:
                self._arriving = None
        if action is ActionType.PREVIOUS_SHORT and shorts.can_previous is False:
            return None, "already at the first Short", False
        if action is ActionType.NEXT_SHORT and shorts.can_next is False:
            return None, "no next Short available", False
        return _Target(client, shorts, tab_id), "", False

    def _tab_target(self) -> tuple[ClientInfo | None, str]:
        if not self.bridge.listening:
            return None, self.bridge.error or "browser bridge not running"
        clients = self.bridge.clients()
        if not clients:
            return None, "browser extension not connected"
        now = self._clock()
        max_age = int(CONTEXT_MAX_AGE_S * NS_PER_S)
        fresh = [
            c
            for c in clients
            if c.context is not None and c.context_ns is not None and now - c.context_ns <= max_age
        ]
        if not fresh:
            return None, "waiting for the browser to report its state"
        focused = [c for c in fresh if c.context.browser_focused]  # type: ignore[union-attr]
        if not focused:
            return None, "the browser is not the active window"
        focused.sort(key=lambda c: c.context.focus_ts, reverse=True)  # type: ignore[union-attr]
        if len(focused) > 1 and focused[0].context.focus_ts == focused[1].context.focus_ts:  # type: ignore[union-attr]
            return None, "several browsers report focus; click the one to control"
        client = focused[0]
        if client.protocol < 2:
            return None, "browser extension is outdated; reload it in the extensions page"
        return client, ""

    def _target_for(self, action: ActionType) -> tuple[_Target | ClientInfo | None, str]:
        if action in TAB_ACTIONS:
            return self._tab_target()
        return self._target(action)

    def check(self, action: ActionType) -> ControllerCheck:
        if action not in SHORTS_ACTIONS and action not in TAB_ACTIONS:
            return ControllerCheck(False, "action not supported by the browser controller")
        if action in TAB_ACTIONS:
            client, reason = self._tab_target()
            return ControllerCheck(client is not None, reason)
        client, reason, transient = self._shorts_target(action)
        self._update_session(client is not None or transient)
        return ControllerCheck(client is not None, reason, transient=transient)

    def status(self) -> YouTubeStatus:
        target, reason, transient = self._shorts_target(None)
        self._update_session(target is not None or transient)
        clients = self.bridge.clients()
        client = target.client if target is not None else None
        shorts = target.shorts if target is not None else None
        return YouTubeStatus(
            listening=self.bridge.listening,
            bridge_error=self.bridge.error,
            connections=len(clients),
            browsers=tuple(sorted(c.browser for c in clients)),
            ready=client is not None,
            reason=reason,
            target_browser=client.browser if client else None,
            signed_in=shorts.signed_in if shorts else None,
            paused=shorts.paused if shorts else None,
            liked=shorts.liked if shorts else None,
            browser_focused=client.context.browser_focused if client and client.context else None,
            preview=any(c.context is not None and c.context.preview is not None for c in clients),
            via_preview=target is not None and target.tab_id is not None,
            preview_short=self._preview_short(clients),
            browser_video=(shorts.video_rect, shorts.window)
            if shorts is not None and shorts.video_rect and shorts.window
            else None,
            browser_short=self._hash(shorts.video_id) if shorts and shorts.video_id else None,
            feed=(shorts.video_id, shorts.paused, shorts.position)
            if shorts is not None and shorts.video_id
            else None,
            rate=shorts.rate if shorts is not None else None,
            loops=shorts.loops if shorts is not None else 0,
            ad=shorts.ad if shorts is not None else None,
            duration=shorts.duration if shorts is not None else None,
        )

    _salt = os.urandom(8)

    def _hash(self, video_id: str) -> str:
        return hashlib.sha256(self._salt + video_id.encode()).hexdigest()[:12]

    def _preview_short(self, clients) -> str | None:  # type: ignore[no-untyped-def]
        for client in clients:
            preview = client.context.preview if client.context is not None else None
            if preview is not None and preview.shorts is not None and preview.shorts.video_id:
                digest = hashlib.sha256(self._salt + preview.shorts.video_id.encode())
                return digest.hexdigest()[:12]
        return None

    # ------------------------------------------------------------------ execution

    def execute(self, action: ActionType, request_id: str, timeout_s: float) -> ActionResult:
        if action is ActionType.TOGGLE_SPEED:
            # Brief 015.2: 1x <-> 1.5x, decided from the rate the page reports.
            found, reason = self._target_for(action)
            if found is None or not isinstance(found, _Target):
                return ActionResult(ActionStatus.REJECTED, reason or "no YouTube Short is active")
            current = found.shorts.rate
            if current is None:
                return ActionResult(ActionStatus.REJECTED, "playback speed unknown")
            target = 1.0 if abs(current - 1.5) < 0.01 else 1.5
            return self.set_playback_rate(target, request_id, timeout_s)
        found, reason = self._target_for(action)
        if found is None:
            return ActionResult(ActionStatus.REJECTED, reason)
        video_id = None
        tab_id = None
        expect_paused = None
        if isinstance(found, _Target):
            client = found.client
            video_id = found.shorts.video_id
            tab_id = found.tab_id
            if action is ActionType.TOGGLE_PLAYBACK:
                # Brief 012: decide from the newest known playback state - this controller's
                # own confirmed result when it is more recent than the browser's report - and
                # send it along so the page toggles only from that state (never twice for one
                # gesture, never back after a delayed or repeated command).
                expect_paused = found.shorts.paused
                last = self._playback
                if last is not None and last[0] == client.client_id and last[1] == video_id:
                    reported = found.shorts.playback_seq
                    if reported is not None and last[3] is not None:
                        newer = last[3] > reported  # the report predates our result
                    else:
                        newer = (self._clock() - last[4]) / 1e9 < PLAYBACK_RESULT_S
                    if newer:
                        expect_paused = last[2]
                if expect_paused is None:
                    return ActionResult(ActionStatus.REJECTED, "playback state unknown")
        else:
            client = found
        response = self.bridge.request(
            client.client_id,
            request_id,
            action.value,
            video_id,
            timeout_s,
            tab_id,
            expect_paused=expect_paused,
        )
        if isinstance(response, str):
            # No confirmation: the command may or may not have taken effect.
            return ActionResult(ActionStatus.UNKNOWN, response)
        if response.outcome == "succeeded" and response.video_id_after:
            self._arriving = (client.client_id, response.video_id_after, self._clock())
        if (
            action is ActionType.TOGGLE_PLAYBACK
            and response.paused is not None
            and video_id is not None
            and response.outcome in ("succeeded", "no_change")
        ):
            self._playback = (
                client.client_id,
                video_id,
                response.paused,
                response.playback_seq,
                self._clock(),
            )
        return self._to_result(response)

    def set_playback_rate(
        self, rate: float, request_id: str, timeout_s: float = 2.5
    ) -> ActionResult:
        """Brief 015: set the speed of the active Short (one of YouTube's own speeds). Not a
        gesture action: the user picks it in the app. The result's detail is the rate read
        back from the page, which is what the app shows."""
        found, reason = self._target_for(ActionType.TOGGLE_PLAYBACK)
        if found is None or not isinstance(found, _Target):
            return ActionResult(ActionStatus.REJECTED, reason or "no YouTube Short is active")
        response = self.bridge.request(
            found.client.client_id,
            request_id,
            "set_playback_rate",
            found.shorts.video_id,
            timeout_s,
            found.tab_id,
            rate=rate,
        )
        if isinstance(response, str):
            return ActionResult(ActionStatus.UNKNOWN, response)
        result = self._to_result(response)
        if response.rate is not None:
            return ActionResult(result.status, result.reason, f"{response.rate:g}x")
        return result

    @staticmethod
    def _to_result(response: CommandResult) -> ActionResult:
        status = _OUTCOMES[response.outcome]
        detail = ""
        if response.tab_index_after is not None and response.tab_count is not None:
            detail = f"tab {response.tab_index_after + 1} of {response.tab_count} active"
        elif response.video_id_after and response.video_id_before:
            detail = "active Short changed"
        elif response.paused is not None:
            detail = "paused" if response.paused else "playing"
        elif response.liked:
            detail = "liked"
        return ActionResult(status, response.reason, detail)

    def cancel_all(self) -> None:
        self.bridge.cancel_all()

    # ------------------------------------------------------------------ sessions

    def refresh(self) -> None:
        """Re-evaluate the Shorts session state (called on bridge changes and periodically)."""
        client, _, transient = self._shorts_target(None)
        self._update_session(client is not None or transient)

    def _update_session(self, active: bool) -> None:
        with self._session_lock:
            if active == self._session_active:
                return
            self._session_active = active
        if self._on_shorts_session is not None:
            try:
                self._on_shorts_session(active)
            except Exception:
                log.exception("Shorts session listener failed")
