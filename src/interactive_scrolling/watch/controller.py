"""Watch Studio (Brief 015.2, M144): standard YouTube videos watched together.

* Each person plays the video **from YouTube** in the official embedded player (the WebView2
  player process, 16:9 window). Nothing is retransmitted; only queue and playback state travel,
  inside the encrypted session.
* The Host (or a solo user) is authoritative: its queue and its player's playback are the
  truth. A Guest follows, and may change playback only while the Host allows feed control, and
  manage the queue only within ``WatchQueue``'s rules.
* When the queue ends, playback stops. Nothing unrelated is ever chosen.

Like the Shared Feed, this is a **development feature** until the app has a YouTube application
identity (PLAYER_IDENTITY_015): the official player may then offer reduced functionality.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable

from PySide6.QtCore import QObject, QTimer, Signal

from interactive_scrolling.actions.types import ActionResult, ActionStatus, ActionType
from interactive_scrolling.watch.queue import Entry, QueueError, WatchQueue, parse_state

log = logging.getLogger(__name__)

SEEK_S = 10.0
CONTROL_ACTIONS = {
    ActionType.WATCH_NEXT.value,
    ActionType.WATCH_PREVIOUS.value,
    ActionType.WATCH_SEEK_FORWARD.value,
    ActionType.WATCH_SEEK_BACK.value,
    ActionType.WATCH_TOGGLE_PLAYBACK.value,
}


class WatchController(QObject):
    changed = Signal()
    _incoming = Signal(dict)

    def __init__(
        self,
        player_factory: Callable[[], object] | None = None,
        clock: Callable[[], float] = time.monotonic,
        parent=None,  # type: ignore[no-untyped-def]
    ) -> None:
        super().__init__(parent)
        if player_factory is None:
            from interactive_scrolling.ui.webview2_player import WebView2Player

            player_factory = lambda: WebView2Player(layout="wide")  # noqa: E731
        self._factory = player_factory
        self._clock = clock
        self.player = None
        self.role = "solo"
        self.name = "You"
        self.peer = ""
        self._send: Callable[[dict], bool] | None = None
        self.guest_may_control: Callable[[], bool] = lambda: True
        self.queue = WatchQueue(host="You")
        self.mirror: dict | None = None
        """Guest: the Host's queue state."""
        self.video: str | None = None
        self.paused = True
        self._base = 0.0
        self._since = clock()
        self.rate = 1.0
        self.message = "Add a video to start."
        self._play_rev = 0
        self._last_play_rev = -1
        self._incoming.connect(self._on_incoming)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

    # ------------------------------------------------------------------ session

    def sync_session(self, role: str, approved: bool, name: str, peer: str | None, send) -> None:  # type: ignore[no-untyped-def]
        role = role if role in ("host", "guest") and approved else "solo"
        if role == self.role and (peer or "") == self.peer:
            return
        if self.role == "guest":
            # Leaving the Host's session: stop following (the player would otherwise keep
            # playing the Host's last video, no longer synchronised).
            if self.player is not None:
                self.player.shutdown()
                self.player = None
            self.video, self.paused = None, True
            self.message = "The session ended; your queue is your own again."
        self.role, self.peer, self._send = role, peer or "", send if role != "solo" else None
        self.name = name or "You"
        if role in ("solo", "host"):
            self.queue.host = self.name
            self.mirror = None
            self._broadcast()
        else:
            self.mirror = None
            self._last_play_rev = -1
        self.changed.emit()

    def on_session_message(self, msg: dict) -> None:
        """A validated ``watch`` message (network thread)."""
        self._incoming.emit(msg)

    @property
    def entries(self) -> list[Entry]:
        if self.role == "guest":
            return list(self.mirror["entries"]) if self.mirror else []
        return list(self.queue.entries)

    @property
    def current(self) -> int:
        if self.role == "guest":
            return self.mirror["current"] if self.mirror else -1
        return self.queue.current

    @property
    def mode(self) -> str:
        return self.mirror["mode"] if self.role == "guest" and self.mirror else self.queue.mode

    # ------------------------------------------------------------------ queue (UI)

    def add(self, video: str) -> str | None:
        try:
            if self.role == "guest":
                self._out({"op": "add", "video": video})
                return None
            self.queue.add(video, self.name)
        except QueueError as exc:
            return str(exc)
        self._broadcast()
        if self.video is None and self.queue.current == -1:
            self._play(self.queue.select(len(self.queue.entries) - 1))
        self.changed.emit()
        return None

    def remove(self, entry_id: str) -> str | None:
        try:
            if self.role == "guest":
                self._out({"op": "remove", "entry": entry_id})
                return None
            self.queue.remove(entry_id, self.name)
        except QueueError as exc:
            return str(exc)
        self._broadcast()
        self.changed.emit()
        return None

    def move(self, entry_id: str, to: int) -> str | None:
        try:
            if self.role == "guest":
                self._out({"op": "move", "entry": entry_id, "to": int(to)})
                return None
            self.queue.move(entry_id, to, self.name)
        except QueueError as exc:
            return str(exc)
        self._broadcast()
        self.changed.emit()
        return None

    def set_mode(self, mode: str) -> None:
        if self.role != "guest" and mode in ("queue", "single"):
            self.queue.mode = mode
            self.queue.rev += 1
            self._broadcast()
            self.changed.emit()

    def set_guest_manage(self, allowed: bool) -> None:
        if self.role == "host":
            self.queue.guest_manage = allowed
            self.queue.rev += 1
            self._broadcast()

    # ------------------------------------------------------------------ playback

    def control(self, action: ActionType, source: str = "button") -> ActionResult:
        """A playback action from a button or a Watch gesture (app action handler)."""
        if self.role == "guest":
            if not self._out({"op": "control", "action": action.value}):
                return ActionResult(ActionStatus.REJECTED, "not connected to the Host")
            return ActionResult(ActionStatus.SUCCEEDED, "", "sent to the Host")
        return self._apply(action)

    def _apply(self, action: ActionType) -> ActionResult:
        if self.video is None and action is not ActionType.WATCH_NEXT:
            return ActionResult(ActionStatus.REJECTED, "nothing is playing")
        if action in (ActionType.WATCH_NEXT, ActionType.WATCH_PREVIOUS):
            if self.queue.mode != "queue":
                return ActionResult(ActionStatus.REJECTED, "single video mode")
            entry = self.queue.next() if action is ActionType.WATCH_NEXT else self.queue.previous()
            if entry is None:
                return ActionResult(
                    ActionStatus.REJECTED,
                    "the queue has no next video"
                    if action is ActionType.WATCH_NEXT
                    else "this is the first video",
                )
            self._play(entry)
            self._broadcast()
            return ActionResult(ActionStatus.SUCCEEDED, "", entry.video)
        if action is ActionType.WATCH_TOGGLE_PLAYBACK:
            self._set(paused=not self.paused)
            return ActionResult(ActionStatus.SUCCEEDED, "", "paused" if self.paused else "playing")
        delta = SEEK_S if action is ActionType.WATCH_SEEK_FORWARD else -SEEK_S
        self._set(position=max(0.0, self.position() + delta))
        return ActionResult(ActionStatus.SUCCEEDED, "", f"{delta:+.0f} s")

    def position(self) -> float:
        if (
            self.player is not None
            and getattr(self.player, "position", -1) >= 0
            and not self.paused
        ):
            return float(self.player.position)
        if self.paused:
            return self._base
        return self._base + (self._clock() - self._since) * self.rate

    def _play(self, entry: Entry | None) -> None:
        if entry is None:
            return
        self.video, self.paused, self._base, self._since = entry.video, False, 0.0, self._clock()
        self.message = f"Playing {entry.video}."
        self._drive()

    def _set(self, paused: bool | None = None, position: float | None = None) -> None:
        pos = self.position() if position is None else position
        self._base, self._since = pos, self._clock()
        if paused is not None:
            self.paused = paused
        self._drive()

    def _drive(self) -> None:
        """Bring this computer's player to the authoritative state and tell the Guest."""
        if self.video is None:
            return
        if self.player is None:
            self.player = self._factory()
            self.player.changed.connect(self._on_player)
            self._timer.start()
        self.player.follow(self.video, self.paused, self._base, self.rate)
        self._play_rev += 1
        self._out(
            {
                "op": "play",
                "rev": self._play_rev,
                "video": self.video,
                "paused": self.paused,
                "t": round(self._base, 2),
                "rate": self.rate,
            },
        )
        self.changed.emit()

    def _on_player(self, state: str) -> None:
        if state == "ended" and self.role != "guest":
            entry = self.queue.next() if self.queue.mode == "queue" else None
            if entry is not None:
                self._play(entry)
                self._broadcast()
            else:
                self.paused = True
                self.message = "The queue has ended."  # nothing unrelated is chosen
                self._drive()
        self.changed.emit()

    def _tick(self) -> None:
        """Host: repeat the playback state once a second (positions drift, messages drop)."""
        if self.role == "host" and self.video is not None:
            self._base, self._since = self.position(), self._clock()
            self._play_rev += 1
            self._out(
                {
                    "op": "play",
                    "rev": self._play_rev,
                    "video": self.video,
                    "paused": self.paused,
                    "t": round(self._base, 2),
                    "rate": self.rate,
                },
            )

    # ------------------------------------------------------------------ messages

    def _out(self, payload: dict) -> bool:
        send = self._send
        return bool(send and send(payload))

    def _broadcast(self) -> None:
        if self.role == "host":
            self._out(self.queue.state())

    def _on_incoming(self, msg: dict) -> None:
        op = msg.get("op")
        try:
            if self.role == "host":
                if op in ("add", "remove", "move"):
                    self.queue.apply_request(msg, self.peer or "Guest")
                    self._broadcast()
                elif op == "control":
                    action = msg.get("action")
                    if action in CONTROL_ACTIONS and self.guest_may_control():
                        self._apply(ActionType(action))
            elif self.role == "guest":
                if op == "state":
                    state = parse_state(msg, self.mirror["rev"] if self.mirror else -1)
                    if state is not None:
                        self.mirror = state
                elif op == "play":
                    self._follow_host(msg)
        except (QueueError, ValueError) as exc:
            log.warning("Watch message refused: %s", exc)
        self.changed.emit()

    def _follow_host(self, msg: dict) -> None:
        from interactive_scrolling.watch.queue import VIDEO_ID

        rev, video, paused, t, rate = (msg.get(k) for k in ("rev", "video", "paused", "t", "rate"))
        if not (
            isinstance(rev, int)
            and isinstance(video, str)
            and VIDEO_ID.match(video)
            and isinstance(paused, bool)
            and isinstance(t, int | float)
            and 0 <= t <= 24 * 3600
            and isinstance(rate, int | float)
            and 0.25 <= rate <= 2.0
        ):
            raise ValueError("bad playback state")
        if rev <= self._last_play_rev:
            return
        self._last_play_rev = rev
        self.video, self.paused, self._base, self._since, self.rate = (
            video,
            paused,
            float(t),
            self._clock(),
            float(rate),
        )
        if self.player is None:
            self.player = self._factory()
            self.player.changed.connect(lambda _s: self.changed.emit())
        self.player.follow(video, paused, float(t), float(rate))

    def shutdown(self) -> None:
        self._timer.stop()
        if self.player is not None:
            self.player.shutdown()
            self.player = None
