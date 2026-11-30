"""Watch Studio queue (Brief 015.2, M144): standard YouTube videos watched together.

The Host's queue is authoritative. Both people may add videos and remove their own pending
entries; the Host may remove any pending entry and reorder; the Guest manages the queue
(removing others' entries, reordering) only with the Host's explicit permission. The current
entry can be changed by the playback owner (the Host, or a Guest with control permission).
When the queue ends, playback stops: nothing unrelated is ever chosen.

Messages (inside the encrypted session, Host-authoritative)::

    Guest -> Host  {"type": "watch", "op": "add" | "remove" | "move" | "select", ...}
    Host -> Guest  {"type": "watch", "op": "state", "rev": n, "entries": [...], "current": i,
                    "guest_manage": bool, "mode": "queue" | "single"}
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field

from interactive_scrolling.integrations.studio.permissions import Grants, QueueEntry, QueueRules

VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_URL_ID = re.compile(
    r"(?:youtube\.com/(?:watch\?(?:.*&)?v=|shorts/|embed/|live/)|youtu\.be/)([A-Za-z0-9_-]{11})"
)
MAX_ENTRIES = 25
"""A state message must fit the session's 2 KB message limit (25 entries: about 1.2 KB)."""
MODES = ("queue", "single")
OPS = ("add", "remove", "move", "select")


class QueueError(ValueError):
    pass


def video_id_of(text: str) -> str | None:
    """A video id from a pasted link or a bare id (only youtube.com / youtu.be links)."""
    text = text.strip()
    if VIDEO_ID.match(text):
        return text
    m = _URL_ID.search(text)
    return m.group(1) if m else None


@dataclass(frozen=True)
class Entry:
    id: str
    video: str
    added_by: str


@dataclass
class WatchQueue:
    host: str
    entries: list[Entry] = field(default_factory=list)
    current: int = -1
    """Index of the playing entry; -1 before the first."""
    guest_manage: bool = False
    """The Host allows the Guest to remove others' entries and reorder."""
    mode: str = "queue"
    rev: int = 0

    # ------------------------------------------------------------------ operations

    def add(self, video: str, by: str) -> Entry:
        if not VIDEO_ID.match(video):
            raise QueueError("not a YouTube video id")
        if len(self.entries) >= MAX_ENTRIES:
            raise QueueError("the queue is full")
        entry = Entry(uuid.uuid4().hex[:8], video, by[:16])
        self.entries.append(entry)
        self._changed()
        return entry

    def remove(self, entry_id: str, by: str) -> None:
        i = self._index(entry_id)
        entry = self.entries[i]
        if i == self.current:
            raise QueueError("the playing video cannot be removed")
        if i < self.current:
            raise QueueError("only pending entries can be removed")
        if not self._rules().can_remove(by, QueueEntry(entry.video, entry.added_by)):
            raise QueueError("only the Host (or the person who added it) can remove this")
        del self.entries[i]
        self._changed()

    def move(self, entry_id: str, to: int, by: str) -> None:
        if not self._rules().can_reorder(by):
            raise QueueError("only the Host can reorder the queue")
        i = self._index(entry_id)
        if i <= self.current:
            raise QueueError("only pending entries can be moved")
        to = max(self.current + 1, min(int(to), len(self.entries) - 1))
        entry = self.entries.pop(i)
        self.entries.insert(to, entry)
        self._changed()

    def select(self, index: int) -> Entry | None:
        """Play entry ``index`` (callers check the playback permission)."""
        if not 0 <= index < len(self.entries):
            raise QueueError("no such entry")
        self.current = index
        self._changed()
        return self.entries[index]

    def next(self) -> Entry | None:
        """The next entry, or None at the end of the queue (playback then stops)."""
        if self.current + 1 >= len(self.entries):
            return None
        return self.select(self.current + 1)

    def previous(self) -> Entry | None:
        if self.current <= 0:
            return None
        return self.select(self.current - 1)

    @property
    def playing(self) -> Entry | None:
        return self.entries[self.current] if 0 <= self.current < len(self.entries) else None

    def _rules(self) -> QueueRules:
        """The approved Brief 012 queue permissions (the single source of these rules)."""
        return QueueRules(self.host, Grants(manage_queue=self.guest_manage))

    def _index(self, entry_id: str) -> int:
        for i, e in enumerate(self.entries):
            if e.id == entry_id:
                return i
        raise QueueError("no such entry")

    def _changed(self) -> None:
        self.rev += 1

    # ------------------------------------------------------------------ messages

    def state(self) -> dict:
        return {
            "type": "watch",
            "op": "state",
            "rev": self.rev,
            "entries": [[e.id, e.video, e.added_by[:16]] for e in self.entries],
            "current": self.current,
            "guest_manage": self.guest_manage,
            "mode": self.mode,
        }

    def apply_request(self, data: dict, by: str) -> None:
        """A Guest's request (the session verified MAC, sequence and approval)."""
        op = data.get("op")
        if op not in OPS:
            raise QueueError("unknown queue operation")
        if op == "add":
            video = data.get("video")
            if not isinstance(video, str):
                raise QueueError("bad video")
            self.add(video, by)
        elif op == "remove":
            self.remove(str(data.get("entry", "")), by)
        elif op == "move":
            to = data.get("to")
            if not isinstance(to, int) or isinstance(to, bool):
                raise QueueError("bad position")
            self.move(str(data.get("entry", "")), to, by)
        elif op == "select":
            raise QueueError("the Guest changes the video with playback permission only")


def parse_state(data: dict, last_rev: int) -> dict | None:
    """The Host's queue state as the Guest receives it (validated), or None if older."""
    rev, entries, current = data.get("rev"), data.get("entries"), data.get("current")
    ok = (
        isinstance(rev, int)
        and not isinstance(rev, bool)
        and isinstance(entries, list)
        and len(entries) <= MAX_ENTRIES
        and isinstance(current, int)
        and not isinstance(current, bool)
        and -1 <= current < max(1, len(entries))
        and isinstance(data.get("guest_manage"), bool)
        and data.get("mode") in MODES
    )
    if not ok:
        raise QueueError("bad queue state")
    for item in entries:
        if not (
            isinstance(item, list)
            and len(item) == 3
            and isinstance(item[0], str)
            and len(item[0]) <= 32
            and isinstance(item[1], str)
            and VIDEO_ID.match(item[1])
            and isinstance(item[2], str)
            and len(item[2]) <= 24
        ):
            raise QueueError("bad queue entry")
    if rev <= last_rev:
        return None
    return {
        "rev": rev,
        "entries": [Entry(i, v, b) for i, v, b in entries],
        "current": current,
        "guest_manage": data["guest_manage"],
        "mode": data["mode"],
    }
