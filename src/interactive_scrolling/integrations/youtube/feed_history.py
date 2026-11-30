"""Previous / next Short previews (Brief 015.2, M142): which Shorts are around the current one.

The previews show only what this computer already saw: the last frame the app's own live
preview showed of a Short the user watched, kept in memory. Nothing is fetched from YouTube
(no thumbnails, no recommendations) and no extra player exists. Hence:

* *previous*: the Short before the current one in the order watched, when its frame is known;
* *next*: known only after going back - it is the Short the user came from. A Short the user
  has not watched yet is never guessed.

Images are opaque here (``QImage`` in the window). Bounded to ``MAX_SHORTS`` Shorts.
"""

from __future__ import annotations

from collections import OrderedDict

MAX_SHORTS = 30


class FeedHistory:
    def __init__(self) -> None:
        self.ids: list[str] = []
        self.index = -1
        self._frames: OrderedDict[str, object] = OrderedDict()

    def remember(self, video_id: str, image: object) -> None:
        """The last frame shown of ``video_id``."""
        self._frames[video_id] = image
        self._frames.move_to_end(video_id)
        while len(self._frames) > MAX_SHORTS:
            self._frames.popitem(last=False)

    def moved_to(self, video_id: str | None) -> str | None:
        """The Short the browser shows now. Returns "next", "previous", "new" or None."""
        if video_id is None or (self.ids and self.ids[self.index] == video_id):
            return None
        if self.index > 0 and self.ids[self.index - 1] == video_id:
            self.index -= 1
            return "previous"
        if self.index + 1 < len(self.ids) and self.ids[self.index + 1] == video_id:
            self.index += 1
            return "next"
        del self.ids[self.index + 1 :]
        self.ids.append(video_id)
        if len(self.ids) > MAX_SHORTS:
            del self.ids[0]
        self.index = len(self.ids) - 1
        return "new"

    def previous(self) -> object | None:
        if self.index > 0:
            return self._frames.get(self.ids[self.index - 1])
        return None

    def next(self) -> object | None:
        if 0 <= self.index < len(self.ids) - 1:
            return self._frames.get(self.ids[self.index + 1])
        return None

    def clear(self) -> None:
        self.ids.clear()
        self.index = -1
        self._frames.clear()
