"""Action registry and routing (Brief 015.2, M141).

Recognition reports *what the hand did* (a ``GestureEvent``); this layer decides *what it means*
in the active context and how it is carried out. The computer-vision code knows nothing about
YouTube, browsers or sessions.

* ``SPECS`` describes every action once: where it executes (the Shorts tab, the browser's tabs,
  or the application itself), whether a gesture may be mapped to it, whether a co-op Guest may
  request it, and which confirmed-event trigger it fires for feedback and custom effects.
* ``ActionRouter`` carries out actions that are **not** gestures (buttons, Auto Scroll) through
  the same controller and application handlers as gestures, on its own worker thread, and
  publishes one ``ActionOutcome`` per final result. The ``ActionDispatcher``'s final records are
  published through the same listeners, so feedback and effects react only to *confirmed*
  results, whatever their source.
* Gesture context (Doomscroll or Watch) is a gesture-to-action mapping; the window installs the
  mapping of the active workspace in the dispatcher (``mapping_for``).
"""

from __future__ import annotations

import logging
import queue
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass

from interactive_scrolling.actions.types import (
    APP_ACTIONS,
    SHORTS_ACTIONS,
    TAB_ACTIONS,
    WATCH_ACTIONS,
    ActionController,
    ActionRecord,
    ActionResult,
    ActionStatus,
    ActionType,
)

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class ActionSpec:
    action: ActionType
    target: str
    """"shorts" (the Shorts tab), "tab" (browser tab switching) or "app" (the application)."""
    mappable: bool
    """A gesture may be mapped to it in Settings."""
    shareable: bool
    """A co-op Guest may request it on the Host's feed (the session enforces its own list)."""
    trigger: str | None
    """Confirmed-event name for feedback and custom effects (``None``: no trigger)."""
    timeout_s: float = 3.0


SPECS: dict[ActionType, ActionSpec] = {
    spec.action: spec
    for spec in (
        ActionSpec(ActionType.NEXT_SHORT, "shorts", True, True, "next_short"),
        ActionSpec(ActionType.PREVIOUS_SHORT, "shorts", True, True, "previous_short"),
        ActionSpec(ActionType.LIKE_SHORT, "shorts", True, False, "like"),
        ActionSpec(ActionType.TOGGLE_PLAYBACK, "shorts", True, True, "play_pause"),
        ActionSpec(ActionType.NEXT_BROWSER_TAB, "tab", True, False, None),
        ActionSpec(ActionType.PREVIOUS_BROWSER_TAB, "tab", True, False, None),
        ActionSpec(ActionType.REFRESH_FEED, "shorts", True, False, "refresh", timeout_s=12.0),
        ActionSpec(ActionType.TOGGLE_SPEED, "shorts", True, False, "speed"),
        ActionSpec(ActionType.TOGGLE_AUTO_SCROLL, "app", True, False, "auto_scroll"),
        ActionSpec(ActionType.WATCH_NEXT, "app", False, False, None),
        ActionSpec(ActionType.WATCH_PREVIOUS, "app", False, False, None),
        ActionSpec(ActionType.WATCH_SEEK_FORWARD, "app", False, False, None),
        ActionSpec(ActionType.WATCH_SEEK_BACK, "app", False, False, None),
        ActionSpec(ActionType.WATCH_TOGGLE_PLAYBACK, "app", False, False, None),
    )
}
TRIGGERS = tuple(sorted({s.trigger for s in SPECS.values() if s.trigger}))


def spec(action: ActionType) -> ActionSpec | None:
    return SPECS.get(action)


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


def check_consistency() -> list[str]:
    """Problems between the registry and the action sets (empty when consistent)."""
    problems = []
    for action, s in SPECS.items():
        expected = {
            "shorts": SHORTS_ACTIONS,
            "tab": TAB_ACTIONS,
            "app": APP_ACTIONS | WATCH_ACTIONS,
        }[s.target]
        if action not in expected:
            problems.append(f"{action.value}: target {s.target} but not in that action set")
    for action in SHORTS_ACTIONS | TAB_ACTIONS | APP_ACTIONS | WATCH_ACTIONS:
        if action not in SPECS:
            problems.append(f"{action.value}: available but not registered")
    return problems


@dataclass(frozen=True)
class ActionOutcome:
    """The final result of one action, from any source."""

    action: ActionType
    status: ActionStatus
    source: str
    """"gesture", "guest", "button" or "auto"."""
    reason: str = ""
    detail: str = ""
    request_id: str = ""
    at: float = 0.0

    @property
    def succeeded(self) -> bool:
        return self.status is ActionStatus.SUCCEEDED

    @property
    def trigger(self) -> str | None:
        s = SPECS.get(self.action)
        return s.trigger if s else None


OutcomeListener = Callable[[ActionOutcome], None]
AppHandler = Callable[[str], ActionResult]
"""Carries out an application action; receives the source, returns the confirmed result."""


class ActionRouter:
    """Non-gesture requests, application handlers and the outcome bus."""

    def __init__(self, dispatcher, clock: Callable[[], float] = time.time) -> None:  # type: ignore[no-untyped-def]
        self._dispatcher = dispatcher
        self._clock = clock
        self._handlers: dict[ActionType, AppHandler] = {}
        self._listeners: list[OutcomeListener] = []
        self._checks: list[Callable[[ActionType, str], str | None]] = []
        self._queue: queue.Queue = queue.Queue(maxsize=4)
        self._seen: set[str] = set()
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._run, name="action-router", daemon=True)
        self._thread.start()
        dispatcher.add_record_listener(self._on_record)

    # ------------------------------------------------------------------ registration

    def register_app_handler(self, action: ActionType, handler: AppHandler) -> None:
        """An application action's handler (also used for gestures mapped to it)."""
        self._handlers[action] = handler
        self._dispatcher.set_app_handler(action, lambda record: handler(record.source))

    def add_request_check(self, check: Callable[[ActionType, str], str | None]) -> None:
        """A rule for non-gesture requests (wellbeing pause, session role): returns a reason to
        refuse, or None. Gestures have the dispatcher's admission checks."""
        self._checks.append(check)

    def add_outcome_listener(self, listener: OutcomeListener) -> None:
        self._listeners.append(listener)

    # ------------------------------------------------------------------ requests

    def request(self, action: ActionType, source: str = "button") -> bool:
        """Carry out ``action`` for a button or Auto Scroll (never blocks; False when the
        queue is full). Gestures go through the dispatcher instead."""
        if action not in SPECS:
            raise ValueError(f"unregistered action {action.value}")
        try:
            self._queue.put_nowait((action, source, uuid.uuid4().hex))
            return True
        except queue.Full:
            self._emit(
                ActionOutcome(action, ActionStatus.REJECTED, source, "busy", at=self._clock())
            )
            return False

    def shutdown(self) -> None:
        self._queue.put(None)
        self._thread.join(timeout=3)

    def _run(self) -> None:
        while True:
            item = self._queue.get()
            if item is None:
                return
            action, source, request_id = item
            try:
                result = self._execute(action, source, request_id)
            except Exception as exc:
                log.exception("Action %s failed", action.value)
                result = ActionResult(ActionStatus.FAILED, f"internal error: {exc}")
            self._emit(
                ActionOutcome(
                    action,
                    result.status,
                    source,
                    result.reason,
                    result.detail,
                    request_id,
                    self._clock(),
                )
            )

    def _execute(self, action: ActionType, source: str, request_id: str) -> ActionResult:
        s = SPECS[action]
        for check in list(self._checks):
            refusal = check(action, source)
            if refusal:
                return ActionResult(ActionStatus.REJECTED, refusal)
        if s.target == "app":
            handler = self._handlers.get(action)
            if handler is None:
                return ActionResult(ActionStatus.REJECTED, "not available here")
            return handler(source)
        controller: ActionController | None = self._dispatcher.controller
        if controller is None:
            return ActionResult(ActionStatus.REJECTED, "browser connection not available")
        check = controller.check(action)
        if not check.ready:
            return ActionResult(ActionStatus.REJECTED, check.reason)
        return controller.execute(action, request_id, s.timeout_s)

    # ------------------------------------------------------------------ outcomes

    def _on_record(self, record: ActionRecord) -> None:
        """Final gesture records become outcomes (once per record)."""
        if not record.status.final or record.action is ActionType.NONE:
            return
        with self._lock:
            if record.record_id in self._seen:
                return  # a duplicate acknowledgement must not trigger twice
            self._seen.add(record.record_id)
            if len(self._seen) > 500:
                self._seen.clear()
        source = "guest" if record.source == "guest" else "gesture"
        self._emit(
            ActionOutcome(
                record.action,
                record.status,
                source,
                record.reason,
                record.detail,
                record.record_id,
                self._clock(),
            )
        )

    def _emit(self, outcome: ActionOutcome) -> None:
        for listener in list(self._listeners):
            try:
                listener(outcome)
            except Exception:
                log.exception("Outcome listener failed")
