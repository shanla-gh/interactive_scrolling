"""RGB hand visual feedback (Brief 016A, M162): the hand overlay changes colour when an action
is confirmed.

Rules (``docs/research/RGB_VISUAL_FEEDBACK_016.md``):

* The colour advances **only** on a confirmed successful action acknowledgement (an
  ``ActionRecord`` with status ``SUCCEEDED``). Recognition alone, rejected, failed, unknown or
  no-change results never change the colour, so the colour is evidence that something happened.
* Gesture Test acknowledgements (recognised, deliberately not executed) do not advance the
  colour; the renderer marks them separately (``test_active``) so a test never looks like a
  real action.
* A visual cooldown (``cooldown_ms``, 450-500 ms by default 475) on the monotonic clock: an
  acknowledgement within the cooldown of the last colour change is **dropped, not queued** - no
  delayed flashes after the hand has stopped. The cooldown is visual only: it is not read by
  recognition or by the dispatcher.
* Modes: ``unified`` (both hands share one colour; the default), ``split`` (each hand advances
  its own colour when that hand's gesture is acknowledged) and ``static`` (never changes).
* Reduced Motion: colour changes are instant; otherwise a short cross-fade (``FADE_MS``). With
  a cooldown of at least 450 ms there are at most about two changes per second, below the
  three-flashes-per-second limit of WCAG 2.3.1.

Qt-free; called on the UI thread (records are delivered there).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from interactive_scrolling.config.settings import (
    DEFAULT_HAND_PALETTE,
    HAND_COLOR_MODES,
    AppearanceSettings,
    parse_hand_palette,
)
from interactive_scrolling.vision.landmarks import Handedness

DEFAULT_PALETTE = parse_hand_palette(DEFAULT_HAND_PALETTE)
MODES = HAND_COLOR_MODES
FADE_MS = 160
MIN_COOLDOWN_MS = 450
MAX_COOLDOWN_MS = 1500


def _mix(a: str, b: str, t: float) -> str:
    ca = [int(a[i : i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb, strict=True))


@dataclass
class _Channel:
    index: int = 0
    previous: str | None = None
    changed_ns: int | None = None


class HandFeedback:
    def __init__(
        self,
        mode: str = "unified",
        palette: tuple[str, ...] = DEFAULT_PALETTE,
        cooldown_ms: int = 475,
        reduced_motion: Callable[[], bool] = lambda: False,
        clock_ns: Callable[[], int] = time.monotonic_ns,
    ) -> None:
        self._clock = clock_ns
        self._reduced = reduced_motion
        self.configure(mode, palette, cooldown_ms)
        self._seen: dict[str, None] = {}
        self.dropped = 0
        """Acknowledgements ignored by the visual cooldown (for tests and diagnostics)."""
        self.changes = 0

    def configure(self, mode: str, palette: tuple[str, ...], cooldown_ms: int) -> None:
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        if not MIN_COOLDOWN_MS <= cooldown_ms <= MAX_COOLDOWN_MS:
            raise ValueError(f"cooldown must be {MIN_COOLDOWN_MS}-{MAX_COOLDOWN_MS} ms")
        self.mode = mode
        self.palette = palette
        self.cooldown_ns = cooldown_ms * 1_000_000
        self._channels = {
            "both": _Channel(),
            Handedness.LEFT: _Channel(index=len(palette) // 2),
            Handedness.RIGHT: _Channel(),
        }
        self._last_change_ns: int | None = None
        self.test_until_ns: int | None = None

    def apply(self, appearance: AppearanceSettings) -> None:
        """Follow the saved settings (keeps the current colour when only the mode is equal)."""
        palette = parse_hand_palette(appearance.hand_palette)
        if (appearance.hand_color_mode, palette, appearance.hand_color_cooldown_ms * 1_000_000) != (
            self.mode,
            self.palette,
            self.cooldown_ns,
        ):
            self.configure(appearance.hand_color_mode, palette, appearance.hand_color_cooldown_ms)

    # ------------------------------------------------------------------ input

    def acknowledge(self, handedness: Handedness, *, test: bool = False) -> bool:
        """A confirmed acknowledgement. Returns whether the visual changed."""
        if self.mode == "static" and not test:
            return False
        now = self._clock()
        if self._last_change_ns is not None and now - self._last_change_ns < self.cooldown_ns:
            self.dropped += 1
            return False
        self._last_change_ns = now
        if test:
            self.test_until_ns = now + self.cooldown_ns
            return True
        channel = self._channel(handedness)
        channel.previous = self.palette[channel.index % len(self.palette)]
        channel.index = (channel.index + 1) % len(self.palette)
        channel.changed_ns = now
        self.changes += 1
        return True

    def on_record(self, record) -> bool:  # type: ignore[no-untyped-def]
        """An ``ActionRecord`` from the dispatcher (any status; only acknowledgements count)."""
        from interactive_scrolling.actions.types import ActionStatus, ActionType, ControlMode

        if record.action is ActionType.NONE or record.source != "local":
            return False  # only this computer's own hand; guest gestures are not this hand
        if not record.status.final or record.record_id in self._seen:
            return False  # one acknowledgement per record, however often it is re-sent
        self._seen[record.record_id] = None
        if len(self._seen) > 256:
            del self._seen[next(iter(self._seen))]
        if record.status is ActionStatus.SUCCEEDED:
            return self.acknowledge(record.event.handedness)
        if record.status is ActionStatus.NOT_EXECUTED and record.mode is ControlMode.GESTURE_TEST:
            return self.acknowledge(record.event.handedness, test=True)
        return False

    # ------------------------------------------------------------------ output

    def _channel(self, handedness: Handedness) -> _Channel:
        if self.mode == "split" and handedness in (Handedness.LEFT, Handedness.RIGHT):
            return self._channels[handedness]
        return self._channels["both"]

    def color_for(self, handedness: Handedness, static_color: str) -> str:
        """The colour to draw a hand with now (``static_color`` in static mode)."""
        if self.mode == "static":
            return static_color
        channel = self._channel(handedness)
        color = self.palette[channel.index % len(self.palette)]
        if channel.previous is None or channel.changed_ns is None or self._reduced():
            return color
        t = (self._clock() - channel.changed_ns) / (FADE_MS * 1_000_000)
        return color if t >= 1 else _mix(channel.previous, color, max(t, 0.0))

    def test_active(self) -> bool:
        return self.test_until_ns is not None and self._clock() < self.test_until_ns
