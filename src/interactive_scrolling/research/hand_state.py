"""Hand state and Double Fist candidate (Brief 016A, M160). **Research only; not in production.**

Approved future interaction: closing the fist twice in quick succession ("double fist").
The **right** hand toggles playback speed 1x / 1.5x, the **left** hand toggles Auto Scroll.
Hands are the user's anatomical hands.

Anatomical handedness: on this project's unmirrored camera frames MediaPipe's label agrees
with anatomy for most frames, but not all: in the development recordings 1.6 % and 3.4 % of the
single-hand frames of right-hand sessions, and 0.3 % and 9.9 % of left-hand sessions, carry the
other label (Brief 016A measurement). A per-frame label would therefore send about one
left-hand frame in ten to the right-hand action. The candidate keeps a hand *track* (nearest
wrist) and uses the majority label of its recent frames (``vote_frames``); an event needs a
clear majority (``min_vote``), otherwise it is withheld (never guessed).

Recognition, per track:

* states from the production pose classifier (``gestures.pose.analyze_pose``): fist, open or
  other; a state counts after ``min_state_s`` (single-frame flickers do not);
* a double fist is fist -> open -> fist (v1: any non-fist release), the release lasting
  ``min_release_s`` to ``max_release_s``, the whole sequence within ``max_total_s``, starting
  from a non-fist hand;
* the hand must be still: median palm speed over the sequence at most ``max_palm_speed``
  palm lengths per second (a fist *swipe* is a moving fist: not a double fist);
* after an event, the hand must open again (``rearm``) before another: one event per gesture.

Open Palm timing is not changed. The release between two fists is short (at most
``max_release_s`` = 0.6 s), below the production ``stop_hold_s`` (0.8 s), so a double fist does
not hold an open palm long enough to pause - ``scripts/hand_state_lab_016.py`` checks what the
production engine actually emits on the same frames.
"""

from __future__ import annotations

import itertools
import math
from collections import deque
from dataclasses import dataclass, field

import numpy as np

from interactive_scrolling.gestures.pose import PoseLabel, analyze_pose
from interactive_scrolling.research.lifecycle import LabEvent
from interactive_scrolling.vision.landmarks import Handedness, TrackingResult

NS = 1_000_000_000
ACTIONS = {Handedness.RIGHT: "speed_toggle", Handedness.LEFT: "auto_scroll_toggle"}


@dataclass(frozen=True)
class HandStateParams:
    min_state_s: float = 0.06
    min_release_s: float = 0.08
    max_release_s: float = 0.6
    max_total_s: float = 1.4
    max_palm_speed: float = 1.5
    vote_frames: int = 15
    min_vote: float = 0.7
    max_track_jump_palms: float = 2.5
    open_release: bool = True
    """v2: the release between the fists must be an open hand (close, open, close). v1
    (False) accepted any non-fist state and fired on pointing swipes, where the pose
    classifier flickers between fist and pointing (Brief 016A measurement)."""


@dataclass
class _Track:
    wrist: tuple[float, float]
    scale: float
    last_ns: int
    labels: deque = field(default_factory=lambda: deque(maxlen=15))
    state: str = "other"
    state_since_ns: int = 0
    candidate: str = "other"
    candidate_since_ns: int = 0
    history: list = field(default_factory=list)
    """Confirmed state changes: (t_ns, state)."""
    palm: deque = field(default_factory=lambda: deque(maxlen=60))
    armed: bool = True


def _state(label: PoseLabel) -> str:
    if label is PoseLabel.FIST:
        return "fist"
    if label is PoseLabel.OPEN_PALM:
        return "open"
    return "other"


class DoubleFistRecognizer:
    name = "double_fist"

    def __init__(self, params: HandStateParams | None = None) -> None:
        self.p = params or HandStateParams()
        self.reset()

    def reset(self) -> None:
        self._tracks: list[_Track] = []
        self.withheld = 0
        """Double fists recognised but withheld because the hand's label was not clear."""

    # ------------------------------------------------------------------ tracking

    def _assign(self, t: int, w: int, h: int, hands) -> list[tuple[_Track, object]]:  # type: ignore[no-untyped-def]
        out = []
        free = [tr for tr in self._tracks if t - tr.last_ns < int(0.5 * NS)]
        for hand in hands:
            lm = hand.landmarks
            wrist = (float(lm[0, 0]) * w, float(lm[0, 1]) * h)
            scale = max(math.hypot((lm[9, 0] - lm[0, 0]) * w, (lm[9, 1] - lm[0, 1]) * h), 1.0)
            best = min(free, key=lambda tr: math.dist(tr.wrist, wrist), default=None)
            if (
                best is not None
                and math.dist(best.wrist, wrist) <= self.p.max_track_jump_palms * scale
            ):
                free.remove(best)
                track = best
            else:
                track = _Track(wrist, scale, t, deque(maxlen=self.p.vote_frames))
                track.state_since_ns = track.candidate_since_ns = t
                self._tracks.append(track)
            track.wrist, track.scale, track.last_ns = wrist, scale, t
            out.append((track, hand))
        self._tracks = [tr for tr in self._tracks if t - tr.last_ns < int(0.5 * NS)]
        return out

    def anatomical(self, track: _Track) -> Handedness | None:
        """The majority label of the track's recent frames, if it is clear."""
        if not track.labels:
            return None
        right = sum(lab is Handedness.RIGHT for lab in track.labels)
        left = sum(lab is Handedness.LEFT for lab in track.labels)
        n = len(track.labels)
        if right / n >= self.p.min_vote:
            return Handedness.RIGHT
        if left / n >= self.p.min_vote:
            return Handedness.LEFT
        return None

    # ------------------------------------------------------------------ recognition

    def update(self, tracking: TrackingResult) -> list[LabEvent]:
        t = tracking.timestamp_ns
        w, h = tracking.image_width, tracking.image_height
        events = []
        for track, hand in self._assign(t, w, h, tracking.hands):
            track.labels.append(hand.handedness)
            lm = hand.landmarks
            track.palm.append(
                (
                    t,
                    float(np.mean(lm[[0, 5, 9, 13, 17], 0])) * w,
                    float(np.mean(lm[[0, 5, 9, 13, 17], 1])) * h,
                )
            )
            state = _state(analyze_pose(hand, w, h).label)
            if state != track.candidate:
                track.candidate, track.candidate_since_ns = state, t
            if track.candidate != track.state and t - track.candidate_since_ns >= int(
                self.p.min_state_s * NS
            ):
                track.state, track.state_since_ns = track.candidate, track.candidate_since_ns
                track.history.append((track.state_since_ns, track.state))
                track.history = track.history[-6:]
                if track.state != "fist":
                    track.armed = True
                event = self._check(track, t)
                if event is not None:
                    events.append(event)
        return events

    def _check(self, track: _Track, t: int) -> LabEvent | None:
        hist = track.history
        if not track.armed or len(hist) < 3 or hist[-1][1] != "fist":
            return None
        (t1, s1), (t2, s2), (t3, _) = hist[-3], hist[-2], hist[-1]
        if s1 != "fist" or s2 == "fist" or (self.p.open_release and s2 != "open"):
            return None
        release = (t3 - t2) / NS
        if not self.p.min_release_s <= release <= self.p.max_release_s:
            return None
        # The first fist must start from a non-fist hand (not a fist held from long before).
        if len(hist) >= 4 and hist[-4][1] == "fist":
            return None
        if (t3 - t1) / NS > self.p.max_total_s:
            return None
        if self._palm_speed(track, t1) > self.p.max_palm_speed:
            return None
        track.armed = False
        hand = self.anatomical(track)
        if hand is None:
            self.withheld += 1
            return None
        return LabEvent(t, f"double_fist_{hand.value.lower()}", t1, ACTIONS[hand])

    def _palm_speed(self, track: _Track, since_ns: int) -> float:
        pts = [p for p in track.palm if p[0] >= since_ns]
        if len(pts) < 3:
            return 0.0
        speeds = [
            math.dist(a[1:], b[1:]) / max((b[0] - a[0]) / NS, 1e-3) / track.scale
            for a, b in itertools.pairwise(pts)
        ]
        return float(np.median(speeds))
