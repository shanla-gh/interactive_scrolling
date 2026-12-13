"""Controlled motion-lifecycle trajectories (Brief 016A, CP 156.3).

A *scenario* is a scripted sequence of physical movements of one hand - intended strokes,
natural returns, deliberate reversals, small non-command movements - rendered frame by frame
into hand observations through the articulated synthetic hand (``research.synthetic_hand``).
Every scenario carries the ground truth of each movement (what the person *meant*), so a
recognizer's events can be matched to physical movements, not only counted per prompt.

What the generator models, and the assumption behind each choice (``ASSUMPTIONS``):

* **Movement profile**: minimum-jerk position (``10u^3 - 15u^4 + 6u^5``), the standard model of
  point-to-point human reaching; real flicks are more asymmetric.
* **Return speed**: natural returns are slower than the stroke by default (Brief 014: the
  stroke was the faster movement in 83 % of 270 real stroke/return pairs); scenarios set the
  ratio explicitly, including the 17 % where the return is as fast or faster.
* **Pose loss in fast motion**: ``pose="lost_mid"`` replaces the pointing pose by a curled,
  unclassified index finger over the middle of the movement (motion blur; Brief 014: about half
  the real strokes carry the pointing label in under 50 % of their frames). ``lost_all`` loses it
  for the whole movement.
* **Tracking**: dropouts remove the hand for a time span; ``appear_s`` starts tracking only at
  that time (a hand re-detected while already moving).
* **Camera**: a frame rate, timestamp jitter (host arrival, Gaussian), and ``repeat_every``: a
  driver that pads a slower sensor repeats the previous *observation* (same landmarks, new
  timestamp), as Brief 015.2 measured for 15 unique fps delivered at 30.

The trajectories are physically plausible but simplified: one rigid hand translating in the
image plane, no wrist rotation, no depth change, noise-free landmarks unless ``noise_px`` is set.
**Results on them are engineering evidence about a recognizer's logic, never about natural
gesture accuracy.**
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from interactive_scrolling.research.synthetic_hand import OPEN as OPEN_POSE
from interactive_scrolling.research.synthetic_hand import (
    POINTING,
    Pose,
    index_curl,
    make_observation,
)
from interactive_scrolling.vision.landmarks import Handedness, HandObservation

NS = 1_000_000_000
T0_NS = NS
"""Frame timestamps start here (the engine treats 0 as 'never')."""

ASSUMPTIONS = (
    "minimum-jerk point-to-point profile for every movement",
    "one rigid hand translating in the image plane (no rotation, no depth change)",
    "palm length 95 px in a 1280x720 frame (a hand about 60 cm from a laptop camera)",
    "returns slower than strokes unless the scenario says otherwise (Brief 014: 83 % of pairs)",
    "pose loss in fast motion modelled as a curled index finger mid-movement",
    "a padded camera repeats the previous observation exactly with a new timestamp",
    "0.4 px Gaussian landmark jitter (the whole hand moves together; no per-joint noise)",
)

USER_DIRECTIONS = {"up": (0.0, -1.0), "down": (0.0, 1.0), "left": (-1.0, 0.0), "right": (1.0, 0.0)}
OPPOSITE = {"up": "down", "down": "up", "left": "right", "right": "left"}
COMMAND_KINDS = ("stroke", "reversal")
"""Movement kinds the person means as a command."""


@dataclass(frozen=True)
class Move:
    kind: str
    """``stroke`` (intended command), ``return`` (natural return of the previous stroke),
    ``reversal`` (a deliberate command opposite to the series), ``partial`` (a small movement
    that must not count), ``drift`` (ordinary hand movement)."""
    direction: str
    """In the user's frame: up, down, left, right (the camera image is not mirrored)."""
    amplitude: float
    """Palm lengths."""
    duration: float
    """Seconds."""
    dwell_after: float = 0.05
    pose: str = "pointing"
    """``pointing``, ``lost_mid``, ``lost_all``, ``open``."""

    @property
    def command(self) -> bool:
        return self.kind in COMMAND_KINDS


@dataclass(frozen=True)
class Scenario:
    name: str
    description: str
    moves: tuple[Move, ...]
    fps: float = 30.0
    start_dwell: float = 0.8
    end_dwell: float = 0.8
    jitter_ms: float = 0.0
    repeat_every: int = 0
    """Every n-th frame repeats the previous observation (2: 15 unique of 30 delivered)."""
    dropouts: tuple[tuple[float, float], ...] = ()
    appear_s: float = 0.0
    palm_px: float = 95.0
    noise_px: float = 0.4
    """Landmark position noise (sd, px): a tracker's frame-to-frame jitter on a still hand."""
    seed: int = 1
    assumptions: tuple[str, ...] = field(default=ASSUMPTIONS)


@dataclass(frozen=True)
class TruthMove:
    index: int
    move: Move
    t0_ns: int
    t1_ns: int


@dataclass(frozen=True)
class SyntheticFrame:
    t_ns: int
    hands: tuple[HandObservation, ...]
    move: int | None
    """Index of the movement in progress (``None`` while dwelling)."""
    repeat: bool = False


def min_jerk(u: float) -> float:
    u = min(1.0, max(0.0, u))
    return 10 * u**3 - 15 * u**4 + 6 * u**5


def _pose_for(move: Move, u: float) -> Pose:
    if move.pose == "open":
        return OPEN_POSE
    if move.pose == "lost_all":
        return index_curl(0.6)
    if move.pose == "lost_mid" and 0.2 <= u <= 0.8:
        return index_curl(0.6)
    return POINTING


def timeline(s: Scenario) -> list[TruthMove]:
    t = s.start_dwell
    out = []
    for i, m in enumerate(s.moves):
        out.append(TruthMove(i, m, T0_NS + int(t * NS), T0_NS + int((t + m.duration) * NS)))
        t += m.duration + m.dwell_after
    return out


def duration_s(s: Scenario) -> float:
    return s.start_dwell + sum(m.duration + m.dwell_after for m in s.moves) + s.end_dwell


def render(s: Scenario, start: tuple[float, float] = (640.0, 430.0)) -> list[SyntheticFrame]:
    """Frames of the scenario at its frame rate (timestamps from 1 s, as the engine expects)."""
    rng = random.Random(s.seed)
    moves = timeline(s)
    # Position at the start of each movement (user frame -> image frame: x flips).
    starts = []
    x, y = start
    for tm in moves:
        starts.append((x, y))
        ux, uy = USER_DIRECTIONS[tm.move.direction]
        x += -ux * tm.move.amplitude * s.palm_px
        y += uy * tm.move.amplitude * s.palm_px
    frames: list[SyntheticFrame] = []
    n = int(duration_s(s) * s.fps)
    last: SyntheticFrame | None = None
    last_t = 0
    for i in range(n):
        t = i / s.fps
        t_ns = T0_NS + int(t * NS)
        if s.jitter_ms:
            t_ns += int(rng.gauss(0.0, s.jitter_ms) * 1e6)
        t_ns = max(t_ns, last_t + 1_000_000)
        last_t = t_ns
        if s.repeat_every and last is not None and i % s.repeat_every == s.repeat_every - 1:
            frames.append(SyntheticFrame(t_ns, last.hands, last.move, repeat=True))
            continue
        active: int | None = None
        pos = starts[0] if moves else start
        pose = POINTING
        for k, tm in enumerate(moves):
            t0, t1 = (tm.t0_ns - T0_NS) / NS, (tm.t1_ns - T0_NS) / NS
            if t < t0:
                break
            ux, uy = USER_DIRECTIONS[tm.move.direction]
            span = tm.move.amplitude * s.palm_px
            if t <= t1:
                u = (t - t0) / tm.move.duration
                p = min_jerk(u)
                pos = (starts[k][0] - ux * span * p, starts[k][1] + uy * span * p)
                pose = _pose_for(tm.move, u)
                active = k
                break
            pos = (starts[k][0] - ux * span, starts[k][1] + uy * span)
            pose = OPEN_POSE if tm.move.pose == "open" else POINTING
        hidden = t < s.appear_s or any(a <= t < b for a, b in s.dropouts)
        hands: tuple[HandObservation, ...] = ()
        if not hidden:
            px, py = pos
            if s.noise_px:
                px += rng.gauss(0, s.noise_px)
                py += rng.gauss(0, s.noise_px)
            hands = (make_observation(pose, (px, py), s.palm_px, Handedness.RIGHT),)
        frame = SyntheticFrame(t_ns, hands, active)
        frames.append(frame)
        last = frame
    return frames


def _m(
    kind: str,
    d: str,
    amp: float = 1.2,
    dur: float = 0.22,
    dwell: float = 0.05,
    pose: str = "pointing",
) -> Move:
    return Move(kind, d, amp, dur, dwell, pose)


def rhythmic(
    direction: str,
    n: int,
    stroke_s: float = 0.2,
    return_s: float = 0.3,
    pose: str = "pointing",
    first_pose: str | None = None,
    amp: float = 1.2,
) -> tuple[Move, ...]:
    moves = []
    for i in range(n):
        p = first_pose if (i == 0 and first_pose) else pose
        moves.append(_m("stroke", direction, amp, stroke_s, 0.04, p))
        moves.append(_m("return", OPPOSITE[direction], amp, return_s, 0.12))
    return tuple(moves)


def catalog() -> list[Scenario]:
    """The CP 156.3 scenario set. Each description names what it tests."""
    up_series = rhythmic("up", 6)
    return [
        Scenario(
            "fast_up",
            "one fast upward stroke and a slower natural return",
            (_m("stroke", "up", 1.2, 0.16, 0.05), _m("return", "down", 1.2, 0.30, 0.6)),
        ),
        Scenario(
            "slow_up",
            "one slow upward stroke (0.45 s) and its return",
            (_m("stroke", "up", 1.2, 0.45, 0.1), _m("return", "down", 1.2, 0.5, 0.6)),
        ),
        Scenario(
            "down",
            "one downward stroke and its return",
            (_m("stroke", "down", 1.2, 0.2, 0.05), _m("return", "up", 1.2, 0.3, 0.6)),
        ),
        Scenario(
            "return_as_fast",
            "a stroke whose return is as fast as the stroke (the 17 % case)",
            (_m("stroke", "up", 1.2, 0.2, 0.04), _m("return", "down", 1.2, 0.2, 0.6)),
        ),
        Scenario(
            "deliberate_reversal",
            "two ups, a pause, then two deliberate downs",
            (
                *rhythmic("up", 2),
                _m("stroke", "down", 1.2, 0.2, 0.5),
                _m("return", "up", 1.2, 0.3, 0.12),
                _m("reversal", "down", 1.2, 0.2, 0.04),
                _m("return", "up", 1.2, 0.3, 0.3),
            ),
        ),
        Scenario(
            "missed_first_up",
            "rhythmic up x6; the first stroke loses the pointing pose"
            " (motion blur) - the reported phase-lock onset",
            rhythmic("up", 6, first_pose="lost_all"),
        ),
        Scenario(
            "missed_first_down",
            "rhythmic down x6; the first stroke loses the pose",
            rhythmic("down", 6, first_pose="lost_all"),
        ),
        Scenario("rhythmic_up", "rhythmic up x6, pose held", up_series),
        Scenario("rhythmic_down", "rhythmic down x6, pose held", rhythmic("down", 6)),
        Scenario(
            "rhythmic_up_pose_mid_loss",
            "rhythmic up x6, every stroke loses the pose mid-movement",
            rhythmic("up", 6, pose="lost_mid"),
        ),
        Scenario(
            "dropout_first_stroke",
            "rhythmic up x5; tracking lost during the first stroke",
            rhythmic("up", 5),
            dropouts=((0.85, 1.05),),
        ),
        Scenario(
            "reacquired_moving",
            "the hand is detected only mid-way through the first"
            " stroke (re-detected while moving), then rhythmic up",
            rhythmic("up", 5),
            appear_s=0.88,
        ),
        Scenario(
            "variable_amplitude",
            "rhythmic up with amplitudes 0.9-1.8 palms",
            tuple(
                m
                for a in (0.9, 1.8, 1.2, 1.5, 1.0)
                for m in (_m("stroke", "up", a, 0.2, 0.04), _m("return", "down", a, 0.3, 0.12))
            ),
        ),
        Scenario(
            "variable_velocity",
            "rhythmic up with stroke durations 0.13-0.4 s",
            tuple(
                m
                for d in (0.13, 0.4, 0.2, 0.3, 0.16)
                for m in (
                    _m("stroke", "up", 1.2, d, 0.04),
                    _m("return", "down", 1.2, d * 1.4, 0.12),
                )
            ),
        ),
        Scenario(
            "partial_movements",
            "small up-and-back movements (0.4 palms) that must not count",
            tuple(
                m
                for _ in range(4)
                for m in (
                    _m("partial", "up", 0.4, 0.2, 0.05),
                    _m("partial", "down", 0.4, 0.25, 0.3),
                )
            ),
        ),
        Scenario(
            "ambiguous_return_first",
            "the hand starts at the top: the first movement is a"
            " downward return-like move, then rhythmic up (intent unknowable from motion)",
            (_m("drift", "down", 1.2, 0.25, 0.04), *rhythmic("up", 4)),
        ),
        Scenario("rhythmic_up_15fps", "rhythmic up x6 at 15 fps", up_series, fps=15.0),
        Scenario(
            "rhythmic_up_padded",
            "rhythmic up x6, 30 fps delivered with every second frame a repeat (15 unique fps)",
            up_series,
            repeat_every=2,
        ),
        Scenario(
            "missed_first_up_padded",
            "the phase-lock onset at 15 unique fps padded to 30",
            rhythmic("up", 6, first_pose="lost_all"),
            repeat_every=2,
        ),
        Scenario(
            "rhythmic_up_jitter",
            "rhythmic up x6 with 7 ms arrival jitter (measured 5-7 ms)",
            up_series,
            jitter_ms=7.0,
        ),
        Scenario(
            "open_hand_moves",
            "an open hand moving up and down (ordinary activity)",
            tuple(
                m
                for _ in range(3)
                for m in (
                    _m("drift", "up", 1.2, 0.3, 0.1, "open"),
                    _m("drift", "down", 1.2, 0.35, 0.4, "open"),
                )
            ),
        ),
    ]


def intended(s: Scenario) -> list[TruthMove]:
    return [tm for tm in timeline(s) if tm.move.command]
