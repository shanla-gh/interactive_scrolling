"""Doomscroll Together gaze sharing: rules and validation (Brief 011, M72-M73).

What travels: one normalized position on the Short (``u``, ``v`` in the Short's own
coordinates, or nothing), whether it is inside the Short, and the Short context counter - in
the existing authenticated, sequence-numbered session messages. Never images, landmarks,
head angles, calibration data or anything from the desktop.

Rules (the host enforces them; the guest also only sends when they hold):

* both participants agreed (each one's own "share my gaze" setting) - enabling eye tracking
  never shares anything;
* the connection runs over an encrypted private network (Tailscale and similar VPNs use the
  100.64.0.0/10 range and WireGuard encryption) or on this computer; the session itself is
  authenticated but not encrypted, so on an ordinary Wi-Fi sharing stays off;
* the guest is approved;
* at most ``MAX_PER_S`` messages per second, only the newest position is sent, positions older
  than ``STALE_MS`` are dropped;
* a position must belong to the Short the host currently shows: after the host's Short
  changes, guest positions are ignored for ``GRACE_S`` because the guest sees the host's feed
  through screen sharing with a delay of its own;
* finite numbers in range only; a gaze message can never execute or influence an action.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from typing import Any

from interactive_scrolling.integrations.coop import protocol as p

MAX_PER_S = 20
SEND_INTERVAL_S = 0.1
"""The guest sends at most 10 positions per second (the newest one)."""
STALE_MS = 1000
GRACE_S = 1.5
RANGE = (-0.5, 1.5)
"""Positions slightly outside the Short are valid (looking next to it); further out is noise
or an attack."""


def secure_transport(kind: str) -> bool:
    """``kind`` from ``session.network_kind``: vpn (encrypted private network) or loopback."""
    return kind in ("vpn", "loopback")


def parse_position(data: dict[str, Any]) -> tuple[int, float | None, float | None, bool]:
    """(context, u, v, inside) from a ``gaze`` message; raises ``CoopProtocolError``."""
    ctx = data.get("ctx")
    p.require(p.is_int(ctx) and 0 <= ctx < 2**31, "bad gaze context")
    u, v, inside = data.get("u"), data.get("v"), data.get("inside")
    p.require(isinstance(inside, bool), "bad gaze flag")
    if u is None and v is None:
        p.require(inside is False, "gaze without a position cannot be inside")
        return ctx, None, None, False
    for value in (u, v):
        p.require(
            isinstance(value, int | float)
            and not isinstance(value, bool)
            and math.isfinite(value)
            and RANGE[0] <= value <= RANGE[1],
            "gaze position out of range",
        )
    inside_check = 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0  # type: ignore[operator]
    p.require(inside == inside_check, "inconsistent gaze flag")
    return ctx, float(u), float(v), inside  # type: ignore[arg-type]


def position_payload(ctx: int, u: float | None, v: float | None, inside: bool) -> dict[str, Any]:
    if u is None or v is None:
        return {"type": "gaze", "ctx": ctx, "u": None, "v": None, "inside": False}
    return {
        "type": "gaze",
        "ctx": ctx,
        "u": round(float(u), 3),
        "v": round(float(v), 3),
        "inside": bool(inside),
    }


@dataclass
class HostGaze:
    """The host's view of gaze sharing in its session."""

    host_consent: bool = False
    guest_consent: bool = False
    guest_capable: bool = False
    """The guest understands gaze messages (it sent a consent message)."""
    secure: bool = False
    context: int = 0
    context_since: float = 0.0
    times: deque = field(default_factory=lambda: deque(maxlen=MAX_PER_S))
    accepted: int = 0
    dropped: dict[str, int] = field(default_factory=dict)

    @property
    def active(self) -> bool:
        return self.host_consent and self.guest_consent and self.secure

    def state_payload(self) -> dict[str, Any]:
        return {
            "type": "gaze_state",
            "share": self.host_consent,
            "secure": self.secure,
            "ctx": self.context,
        }

    def drop(self, reason: str) -> None:
        self.dropped[reason] = self.dropped.get(reason, 0) + 1

    def accept(self, ctx: int, sent_ms: int, now: float, now_ms: float, offset_ms: float) -> bool:
        """Whether a validated position may be shown (counts the reason when not)."""
        if not self.active:
            self.drop("sharing not agreed or connection not encrypted")
            return False
        if len(self.times) == MAX_PER_S and now - self.times[0] < 1.0:
            self.drop("rate limit")
            return False
        self.times.append(now)
        if ctx != self.context or now - self.context_since < GRACE_S:
            self.drop("another Short")
            return False
        if now_ms - (sent_ms - offset_ms) > STALE_MS:
            self.drop("too old")
            return False
        self.accepted += 1
        return True


@dataclass
class GuestGaze:
    """The guest's view: what the host allows and when it last sent."""

    host_share: bool = False
    secure: bool = False
    context: int = 0
    consent: bool = False
    last_sent: float = -1e9
    sent: int = 0

    @property
    def active(self) -> bool:
        return self.consent and self.host_share and self.secure

    def due(self, now: float) -> bool:
        return self.active and now - self.last_sent >= SEND_INTERVAL_S
