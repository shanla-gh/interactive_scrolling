# ruff: noqa: E501 - long detail strings
"""Automatic failure analysis of engine observations (Brief 015, CP 131.2, 132.3, 132.4).

Input: per-frame records (from the recorder or from ``replay``) and, when available, the
person's annotations. Without annotations nothing is called a failure: patterns are reported
as **suspicious** with a short clip window for review. With annotations, engine events are
scored against the intended gestures.

Suspicious patterns:
* ``missed_then_opposite`` - a stroke in direction D was rejected and, within ``PHASE_S``, the
  engine recognized the opposite of D with no D in between: the reported "missed Up, then its
  return became Down" (phase-lock onset);
* ``suppressed_series`` - after a recognized command, two or more strokes of the opposite
  direction are suppressed as returns within ``SERIES_S``: a possible wrong phase;
* ``tracking_loss_fast`` - the hand disappears right after moving fast (motion blur);
* ``slow_decision`` - qualified-to-confirmed longer than ``SLOW_S``;
* ``near_threshold`` - a "too short" rejection that reached ``NEAR`` of the required travel;
* ``hand_change`` - the control hand or its handedness changed within ``HAND_CHANGE_S``.
"""

from __future__ import annotations

import itertools
from collections import Counter

OPPOSITE = {
    "index_swipe_up": "index_swipe_down",
    "index_swipe_down": "index_swipe_up",
    "index_swipe_left": "index_swipe_right",
    "index_swipe_right": "index_swipe_left",
}
LABEL_TO_GESTURE = {
    "intended_up": "index_swipe_up",
    "intended_down": "index_swipe_down",
    "intended_left": "index_swipe_left",
    "intended_right": "index_swipe_right",
    "open_palm": "stop_gesture",
    "half_heart": "half_heart",
}
NEGATIVE_LABELS = ("ordinary_activity", "natural_return")
PHASE_S = 1.5
SERIES_S = 3.0
SLOW_S = 0.3
NEAR = 0.85
FAST_PALMS_S = 4.0
HAND_CHANGE_S = 1.0
CLIP_PAD_S = 1.5
REPEAT_N = 3
"""Brief 015.2: this many rejections of one stroke within ``SERIES_S`` is a repeated failure."""
DUPLICATE_MAX = 2
"""A frame repeats the last when no grey pixel (0-255, full resolution) differs by more than
this. Measured on the laptop camera (Brief 015.2): driver repeats differ by exactly 0, while
new frames of a still scene carry sensor noise across the whole image. A maximum (not a mean)
also keeps a small moving hand on a still, denoised background from counting as a repeat."""
MATCH_PAD_S = 0.6
NS = 1_000_000_000
MISS_CODES = ("too_short", "pose", "not_armed", "diagonal", "too_long", "too_slow", "tracking_lost")


def _code(rej: dict) -> str:
    return str(rej.get("code", "")).split(".")[-1].lower()


def events_of(records: list[dict]) -> list[dict]:
    out = []
    for r in records:
        e = r.get("engine") or {}
        for ev in e.get("events", []):
            out.append({"t_ns": r["capture_ns"], **ev})
    return out


def rejections_of(records: list[dict]) -> list[dict]:
    out = []
    for r in records:
        rej = (r.get("engine") or {}).get("rejection")
        if rej:
            out.append({"t_ns": r["capture_ns"], **rej, "code": _code(rej)})
    return out


def _clip(t: int) -> tuple[int, int]:
    return t - int(CLIP_PAD_S * NS), t + int(CLIP_PAD_S * NS)


def _palm_scale(lm: list) -> float:
    (x0, y0), (x9, y9) = lm[0][:2], lm[9][:2]
    return max(((x9 - x0) ** 2 + (y9 - y0) ** 2) ** 0.5, 1e-6)


def suspicious(records: list[dict]) -> list[dict]:
    found: list[dict] = []
    events = events_of(records)
    rejections = rejections_of(records)
    # Rejections repeat on consecutive frames for one stroke: keep the first of each run.
    firsts = []
    for r in rejections:
        if (
            firsts
            and firsts[-1]["gesture"] == r["gesture"]
            and firsts[-1]["code"] == r["code"]
            and r["t_ns"] - firsts[-1]["t_ns"] < 0.25 * NS
        ):
            continue
        firsts.append(r)
    for rej in firsts:
        g = rej["gesture"]
        if g not in OPPOSITE or rej["code"] not in MISS_CODES:
            continue
        later = [e for e in events if rej["t_ns"] < e["t_ns"] <= rej["t_ns"] + PHASE_S * NS]
        same = [e for e in later if e["gesture"] == g]
        opposite = [e for e in later if e["gesture"] == OPPOSITE[g]]
        if opposite and (not same or same[0]["t_ns"] > opposite[0]["t_ns"]):
            found.append(
                {
                    "kind": "missed_then_opposite",
                    "t_ns": rej["t_ns"],
                    "clip": _clip(rej["t_ns"]),
                    "detail": f"{g} rejected ({rej['code']}: {rej.get('reason', '')}), then {OPPOSITE[g]} after {(opposite[0]['t_ns'] - rej['t_ns']) / NS:.2f} s",
                }
            )
    for e in events:
        g = e["gesture"]
        if g not in OPPOSITE:
            continue
        supp = [
            r
            for r in firsts
            if r["gesture"] == OPPOSITE[g]
            and r["code"] == "return"
            and e["t_ns"] < r["t_ns"] <= e["t_ns"] + SERIES_S * NS
        ]
        if len(supp) >= 2:
            found.append(
                {
                    "kind": "suppressed_series",
                    "t_ns": e["t_ns"],
                    "clip": (e["t_ns"] - int(0.5 * NS), supp[-1]["t_ns"] + int(1.0 * NS)),
                    "detail": f"{g} recognized, then {len(supp)} {OPPOSITE[g]} strokes suppressed as returns",
                }
            )
    # Brief 015.2 (CP 148.5): the same stroke rejected again and again with no success between.
    i = 0
    while i < len(firsts):
        g = firsts[i]["gesture"]
        if g not in OPPOSITE or firsts[i]["code"] not in MISS_CODES:
            i += 1
            continue
        run = [firsts[i]]
        for r in firsts[i + 1 :]:
            if r["t_ns"] - run[0]["t_ns"] > SERIES_S * NS:
                break
            if r["gesture"] == g and r["code"] in MISS_CODES:
                if any(
                    e["gesture"] == g and run[-1]["t_ns"] < e["t_ns"] < r["t_ns"] for e in events
                ):
                    break
                run.append(r)
        if len(run) >= REPEAT_N:
            found.append(
                {
                    "kind": "repeated_failures",
                    "t_ns": run[0]["t_ns"],
                    "clip": (run[0]["t_ns"] - int(0.5 * NS), run[-1]["t_ns"] + int(1.0 * NS)),
                    "detail": f"{g} rejected {len(run)} times in {(run[-1]['t_ns'] - run[0]['t_ns']) / NS:.1f} s without success ({', '.join(sorted({r['code'] for r in run}))})",
                }
            )
            i = firsts.index(run[-1]) + 1
        else:
            i += 1
    for e in events:
        if (e.get("decision_s") or 0) > SLOW_S:
            found.append(
                {
                    "kind": "slow_decision",
                    "t_ns": e["t_ns"],
                    "clip": _clip(e["t_ns"]),
                    "detail": f"{e['gesture']} decided {e['decision_s']:.2f} s after the stroke qualified",
                }
            )
    for rej in firsts:
        m, req = rej.get("measured"), rej.get("required")
        if (
            rej["code"] == "too_short"
            and isinstance(m, int | float)
            and isinstance(req, int | float)
            and req > 0
            and m >= NEAR * req
        ):
            found.append(
                {
                    "kind": "near_threshold",
                    "t_ns": rej["t_ns"],
                    "clip": _clip(rej["t_ns"]),
                    "detail": f"{rej['gesture']} reached {m:.2f} of {req:.2f}",
                }
            )
    speeds: dict[int, float] = {}
    for prev, r in itertools.pairwise(records):
        if prev.get("hands") and r.get("hands"):
            p, c = prev["hands"][0]["lm"], r["hands"][0]["lm"]
            dt = max((r["capture_ns"] - prev["capture_ns"]) / NS, 1e-3)
            dist = ((c[8][0] - p[8][0]) ** 2 + (c[8][1] - p[8][1]) ** 2) ** 0.5
            speeds[id(r)] = dist / _palm_scale(c) / dt
    for prev, r in itertools.pairwise(records):
        if prev.get("hands") and not r.get("hands"):
            speed = speeds.get(id(prev), 0.0)
            if speed >= FAST_PALMS_S:
                found.append(
                    {
                        "kind": "tracking_loss_fast",
                        "t_ns": r["capture_ns"],
                        "clip": _clip(r["capture_ns"]),
                        "detail": f"hand lost right after moving {speed:.1f} palms/s",
                    }
                )
    last_hand = None
    for r in records:
        e = r.get("engine") or {}
        ident = (e.get("track"), e.get("handedness"))
        if ident[0] is None:
            continue
        if (
            last_hand is not None
            and ident != last_hand[0]
            and (r["capture_ns"] - last_hand[1]) < HAND_CHANGE_S * NS
        ):
            found.append(
                {
                    "kind": "hand_change",
                    "t_ns": r["capture_ns"],
                    "clip": _clip(r["capture_ns"]),
                    "detail": f"control hand {last_hand[0]} -> {ident}",
                }
            )
        last_hand = (ident, r["capture_ns"])
    found.sort(key=lambda f: f["t_ns"])
    return found


def score(records: list[dict], annotations: list) -> dict:
    """Engine events against the person's annotated intent (annotations: ``Annotation``s)."""
    events = events_of(records)
    pad = int(MATCH_PAD_S * NS)
    intended = [
        a for a in annotations if a.label in LABEL_TO_GESTURE and a.cls in ("verified", "imperfect")
    ]
    negatives = [a for a in annotations if a.label in NEGATIVE_LABELS]
    used: set[int] = set()
    out: Counter = Counter()
    per_label: dict[str, Counter] = {}
    # Labelled returns and ordinary activity claim their events first: a command during a
    # natural return is a return error, the more specific finding (not "wrong direction").
    for a in negatives:
        inside = [i for i, e in enumerate(events) if a.start_ns <= e["t_ns"] <= a.end_ns]
        key = "return_commands" if a.label == "natural_return" else "false_in_activity"
        out[key] += len(inside)
        used.update(inside)
    for a in intended:
        want = LABEL_TO_GESTURE[a.label]
        c = per_label.setdefault(a.label, Counter())
        c["intended"] += 1
        inside = [
            i
            for i, e in enumerate(events)
            if a.start_ns - pad <= e["t_ns"] <= a.end_ns + pad and i not in used
        ]
        hits = [i for i in inside if events[i]["gesture"] == want]
        wrong = [i for i in inside if events[i]["gesture"] == OPPOSITE.get(want)]
        if hits:
            c["correct"] += 1
            out["correct"] += 1
            if len(hits) > 1:
                c["duplicates"] += len(hits) - 1
                out["duplicates"] += len(hits) - 1
        else:
            c["missed"] += 1
            out["missed"] += 1
        if wrong:
            c["wrong"] += len(wrong)
            out["wrong"] += len(wrong)
        used.update(inside)
    out["unannotated_events"] = len(events) - len(used)
    return {"totals": dict(out), "per_label": {k: dict(v) for k, v in per_label.items()}}


def unique_frames(frames) -> dict:  # type: ignore[no-untyped-def]
    """Brief 015.2 (CP 148.2): how many delivered frames are new camera observations.

    A camera set to 60 fps may deliver repeated images (the driver duplicates frames when the
    sensor runs slower, for example in low light). ``frames`` yields ``(t_ns, rgb)``; a frame
    whose grey image differs from the previous one by at most
    ``DUPLICATE_MAX`` in every pixel counts as a repeat."""
    import cv2
    import numpy as np

    last = None
    total = repeats = 0
    first_ns = last_ns = None
    for t_ns, rgb in frames:
        grey = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.int16)
        if last is not None and int(np.abs(grey - last).max()) <= DUPLICATE_MAX:
            repeats += 1
        last = grey
        total += 1
        first_ns = t_ns if first_ns is None else first_ns
        last_ns = t_ns
    duration = (last_ns - first_ns) / NS if total > 1 else 0.0
    unique = total - repeats
    return {
        "frames": total,
        "repeated": repeats,
        "delivered_fps": round((total - 1) / duration, 2) if duration else None,
        "unique_fps": round((total - 1) / duration * unique / total, 2) if duration else None,
    }


def summary(records: list[dict]) -> dict:
    ts = [r["capture_ns"] for r in records]
    hand = sum(1 for r in records if r.get("hands"))
    rej = Counter(r["code"] for r in rejections_of(records))
    events = events_of(records)
    decisions = sorted(e.get("decision_s") or 0.0 for e in events if e["gesture"] in OPPOSITE)
    duration = (ts[-1] - ts[0]) / NS if len(ts) > 1 else 0.0
    return {
        "frames": len(records),
        "duration_s": round(duration, 2),
        "fps": round((len(ts) - 1) / duration, 2) if duration else None,
        "hand_present_share": round(hand / len(records), 3) if records else None,
        "events": dict(Counter(e["gesture"] for e in events)),
        "rejections": dict(rej.most_common()),
        "decision_s": None
        if not decisions
        else {
            "median": decisions[len(decisions) // 2],
            "p95": decisions[int(0.95 * (len(decisions) - 1))],
            "max": decisions[-1],
        },
    }
