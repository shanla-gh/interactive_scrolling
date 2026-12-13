"""Causal movement features for temporal models (Brief 016A, M157).

The learning task is the ambiguity at the centre of the phase lock: **at the moment a recognizer
has to decide** - when a movement has travelled ``DECISION_PALMS`` along its axis - is it an
intended stroke or the natural return of a previous one?

* **Examples**: weakly labelled movements of prompted directional segments
  (``research.strokes``; stroke = prompted direction). Only movements that reach the decision
  point become examples.
* **Causality**: every feature uses frames up to the decision time only (the current movement so
  far) and movements that *ended* before it. Nothing from the future of the movement (its final
  amplitude, duration or end) is used - that would leak information a live recognizer does not
  have. The label is never an input: the prompt direction is not a feature, and features are
  expressed relative to the movement's own direction so the model cannot learn "up prompts".
* **Groups**: each example carries its recording as group, for leave-one-recording-out
  validation (frames of one correlated session never appear on both sides of a split).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from interactive_scrolling.gestures.pose import PoseLabel, analyze_pose
from interactive_scrolling.research.strokes import DIRECTION_AXIS, label_segment
from interactive_scrolling.vision.landmarks import Handedness, HandObservation

NS = 1_000_000_000
DECISION_PALMS = 0.8
"""The production swipe distance (``GestureSettings.swipe_min_distance_palms``)."""

FEATURES = (
    "elapsed_s",
    "peak_speed",
    "mean_speed",
    "straightness",
    "pointing_share",
    "open_or_fist_share",
    "palm_share",
    "index_flexion_change",
    "dwell_before_s",
    "prev_exists",
    "prev_opposite",
    "prev_amp",
    "prev_peak_speed",
    "prev_gap_s",
    "speed_ratio_same_elapsed",
    "beyond_prev_start",
    "series_position",
    "frame_interval_ms",
)


@dataclass(frozen=True)
class Example:
    features: tuple[float, ...]
    label: int
    """1 = intended stroke, 0 = natural return."""
    group: str
    t_ns: int
    direction: str


@dataclass
class _Sample:
    t: int
    tip: tuple[float, float]
    palm: tuple[float, float]
    scale: float
    pose: PoseLabel
    index_flexion: float


def _samples(frames: list[dict]) -> list[_Sample]:
    out: list[_Sample] = []
    last = None
    for f in frames:
        hands = f.get("hands") or []
        if not hands:
            continue
        w, h = f["w"], f["h"]

        def tip_of(hd: dict, w: int = w, h: int = h) -> tuple[float, float]:
            return (-hd["lm"][8][0] * w, hd["lm"][8][1] * h)

        hand = hands[0]
        if len(hands) > 1 and last is not None:
            hand = min(hands, key=lambda hd: math.dist(tip_of(hd), last))
        lm = np.asarray(hand["lm"], dtype=np.float32)
        obs = HandObservation(lm, Handedness.from_label(hand.get("handedness", "Right")), None)
        pose = analyze_pose(obs, w, h)
        scale = max(math.hypot((lm[9, 0] - lm[0, 0]) * w, (lm[9, 1] - lm[0, 1]) * h), 1.0)
        tip = tip_of(hand)
        last = tip
        palm = (-lm[9, 0] * w, lm[9, 1] * h)
        out.append(_Sample(f["t_ns"], tip, palm, scale, pose.label, pose.flexion["index"]))
    return out


def segment_examples(frames: list[dict], direction: str, group: str) -> list[Example]:
    """Examples of one prompted directional segment (see the module docstring)."""
    moves = label_segment(frames, direction)
    samples = _samples(frames)
    if len(samples) < 5 or not moves:
        return []
    axis = DIRECTION_AXIS[direction][0]
    scale = float(np.median([s.scale for s in samples]))
    ts = np.array([s.t for s in samples], dtype=np.int64)
    pos = np.array([s.tip[axis] for s in samples]) / scale
    intervals = np.diff(ts) / 1e6
    out: list[Example] = []
    previous = []
    for k, tm in enumerate(moves):
        sign = 1 if DIRECTION_AXIS[tm.move.direction][1] > 0 else -1
        i0 = int(np.searchsorted(ts, tm.t0_ns))
        i1 = int(np.searchsorted(ts, tm.t1_ns, side="right"))
        if i1 - i0 < 2:
            previous.append((tm, sign, i0, i1))
            continue
        travel = (pos[i0:i1] - pos[i0]) * sign
        reached = np.nonzero(travel >= DECISION_PALMS)[0]
        if not len(reached):
            previous.append((tm, sign, i0, i1))
            continue
        idx = i0 + int(reached[0])  # the decision frame: nothing after it is used
        seg = slice(i0, idx + 1)
        t_ns, t0 = int(ts[idx]), int(ts[i0])
        elapsed = max((t_ns - t0) / NS, 1e-3)
        dt = np.maximum(np.diff(ts[seg]) / NS, 1e-3)
        vel = np.diff(pos[seg]) * sign / dt if idx > i0 else np.array([0.0])
        tips = np.array([samples[i].tip for i in range(i0, idx + 1)]) / scale
        path = float(np.sum(np.linalg.norm(np.diff(tips, axis=0), axis=1))) if idx > i0 else 0.0
        net = float(np.linalg.norm(tips[-1] - tips[0]))
        poses = [samples[i].pose for i in range(i0, idx + 1)]
        palm_move = (samples[idx].palm[axis] - samples[i0].palm[axis]) / scale * sign
        prev = previous[-1] if previous else None
        f_prev = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        if prev is not None:
            ptm, psign, p0, p1 = prev
            pvel = np.diff(pos[p0:p1]) * psign / np.maximum(np.diff(ts[p0:p1]) / NS, 1e-3)
            # The previous movement over the same time from its start (like with like).
            same = int(np.searchsorted(ts[p0:p1], ts[p0] + (t_ns - t0)))
            prev_amp_same = abs(pos[min(p0 + same, p1 - 1)] - pos[p0])
            f_prev = [
                1.0,
                1.0 if psign == -sign else 0.0,
                float(ptm.move.amplitude),
                float(pvel.max()) if len(pvel) else 0.0,
                (t0 - ptm.t1_ns) / NS,
                (travel[idx - i0] / prev_amp_same) if prev_amp_same > 1e-3 else 5.0,
                float((pos[idx] - pos[p0]) * sign) if psign == -sign else 0.0,
            ]
        dwell = (t0 - previous[-1][0].t1_ns) / NS if previous else 2.0
        values = (
            elapsed,
            float(vel.max()),
            float(travel[idx - i0] / elapsed),
            net / path if path > 1e-6 else 1.0,
            sum(p is PoseLabel.POINTING for p in poses) / len(poses),
            sum(p in (PoseLabel.OPEN_PALM, PoseLabel.FIST) for p in poses) / len(poses),
            palm_move / max(travel[idx - i0], 1e-3),
            samples[idx].index_flexion - samples[i0].index_flexion,
            min(dwell, 2.0),
            *f_prev[:4],
            min(f_prev[4], 2.0),
            min(f_prev[5], 5.0),
            f_prev[6],
            float(k),
            float(np.median(intervals[max(0, idx - 15) : idx + 1])) if idx else 33.0,
        )
        label = 1 if tm.move.kind == "stroke" else 0
        out.append(Example(tuple(float(v) for v in values), label, group, t_ns, tm.move.direction))
        previous.append((tm, sign, i0, i1))
    return out


def recording_examples(frames: list[dict], group: str, expectation_for) -> list[Example]:  # type: ignore[no-untyped-def]
    """Examples of every single-direction prompted segment of a landmark recording."""
    from collections import defaultdict

    names = {"index_swipe_up": "up", "index_swipe_down": "down"}
    names.update({"index_swipe_left": "left", "index_swipe_right": "right"})
    segments: dict[tuple[int, str], list[dict]] = defaultdict(list)
    for f in frames:
        segments[(f["segment"], f["label"])].append(f)
    out: list[Example] = []
    for (_, label), seg in segments.items():
        e = expectation_for(label, False, any_pose=False)
        if e is None or e.gesture is None or e.also or e.gesture.value not in names:
            continue
        out.extend(segment_examples(seg, names[e.gesture.value], group))
    return out


def session_examples(frames: list[dict], group: str) -> list[Example]:
    """Examples of every directional prompt of a Brief 016 research session (frames from
    ``research.sessions.load_session``; its D016 labels map through ``TASKS``, and
    ``ambiguous`` prompts are never used)."""
    from collections import defaultdict

    from interactive_scrolling.research.sessions import task_of

    segments: dict[tuple[int, str], list[dict]] = defaultdict(list)
    for f in frames:
        segments[(f["segment"], f["label"])].append(f)
    out: list[Example] = []
    for (_, label), seg in segments.items():
        task = task_of(label)
        if task.kind == "direction" and task.value is not None:
            out.extend(segment_examples(seg, task.value, group))
    return out
