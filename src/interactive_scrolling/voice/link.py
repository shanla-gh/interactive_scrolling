"""Voice over a Doomscroll Together session (Brief 015, M121): who offers, and how WebRTC
signalling travels inside the session's 2 KB messages.

* Voice is **off** until each person turns it on. Turning it on sends ``ready``; when both
  sides are ready, the Host's voice page makes the offer and the Guest's answers. Turning it
  off (or leaving the session) sends ``off`` and ends the friend's connection.
* Turning voice on joins the call **without** a microphone: hearing the friend and talking are
  separate decisions (the microphone has its own switch and consent).
* WebRTC messages (an SDP offer is 1.5-4 KB) are split into parts (numbered ``vseq``: the
  session's own ``seq`` is its replay counter) of at most ``PART_CHARS``
  characters, each sent as its own signed session message; reassembly is limited to
  ``MAX_PARTS`` parts and the result is validated like any signalling message.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from interactive_scrolling.voice.host import validate_signal

PART_CHARS = 1200
MAX_PARTS = 16
KINDS = ("ready", "off", "part")


class VoiceLinkError(ValueError):
    pass


def split(msg: dict, seq: int) -> list[dict]:
    text = json.dumps(msg, separators=(",", ":"))
    parts = [text[i : i + PART_CHARS] for i in range(0, len(text), PART_CHARS)] or [""]
    if len(parts) > MAX_PARTS:
        raise VoiceLinkError("signalling message too large")
    return [
        {"type": "voice", "kind": "part", "vseq": seq, "i": i, "n": len(parts), "data": chunk}
        for i, chunk in enumerate(parts)
    ]


def check(data: dict) -> dict:
    """Schema of a received ``voice`` session message (the session already verified its MAC
    and sequence number)."""
    kind = data.get("kind")
    if kind not in KINDS:
        raise VoiceLinkError("unknown voice message")
    if kind == "part":
        seq, i, n, chunk = data.get("vseq"), data.get("i"), data.get("n"), data.get("data")
        ok = (
            isinstance(seq, int)
            and not isinstance(seq, bool)
            and 0 <= seq < 2**31
            and isinstance(n, int)
            and 1 <= n <= MAX_PARTS
            and isinstance(i, int)
            and 0 <= i < n
            and isinstance(chunk, str)
            and len(chunk) <= PART_CHARS
        )
        if not ok:
            raise VoiceLinkError("bad voice part")
    return data


@dataclass
class VoiceLink:
    """State of voice between the two people of one session (one per side)."""

    is_host: bool
    local_on: bool = False
    remote_on: bool = False
    joined: bool = False
    _seq: int = 0
    _parts: dict[int, dict[int, str]] = field(default_factory=dict)

    @property
    def active(self) -> bool:
        return self.local_on and self.remote_on

    def turn_on(self) -> list[dict]:
        self.local_on = True
        return [{"type": "voice", "kind": "ready"}]

    def turn_off(self) -> list[dict]:
        self.local_on = False
        self.joined = False
        self._parts.clear()
        return [{"type": "voice", "kind": "off"}]

    def should_join(self) -> str | None:
        """The role to join with when both sides are ready and this side has not joined."""
        if self.active and not self.joined:
            self.joined = True
            return "offer" if self.is_host else "answer"
        return None

    def outgoing(self, signal: dict) -> list[dict]:
        self._seq += 1
        return split(signal, self._seq)

    def incoming(self, data: dict) -> dict | None:
        """A received voice message. Returns a complete signalling message for the page, or
        ``{"kind": "ready" / "off"}`` for state changes, or None while parts are missing."""
        data = check(data)
        kind = data["kind"]
        if kind == "ready":
            self.remote_on = True
            return {"kind": "ready"}
        if kind == "off":
            self.remote_on = False
            self.joined = False
            self._parts.clear()
            return {"kind": "off"}
        seq, i, n = data["vseq"], data["i"], data["n"]
        if len(self._parts) >= 4 and seq not in self._parts:
            self._parts.pop(min(self._parts))  # never more than a few incomplete messages
        bucket = self._parts.setdefault(seq, {})
        bucket[i] = data["data"]
        if len(bucket) < n:
            return None
        del self._parts[seq]
        text = "".join(bucket[k] for k in range(n))
        try:
            return {"kind": "signal", "msg": validate_signal(text)}
        except (ValueError, TypeError) as exc:
            raise VoiceLinkError(f"bad signalling message: {exc}") from exc
