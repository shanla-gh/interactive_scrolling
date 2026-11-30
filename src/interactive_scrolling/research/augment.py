"""Label-correct augmentation of landmark sequences - development data only (CP 131.5).

Every transform returns new records **and** the transformed labels, so an augmented example
never contradicts its intended gesture:

* ``mirror``: x -> 1 - x for every landmark; the hand's handedness swaps (Left <-> Right);
  ``intended_left`` <-> ``intended_right``, ``circle_cw`` <-> ``circle_ccw``,
  ``double_fist_left`` <-> ``double_fist_right``; up / down unchanged;
* ``time_scale``: timestamps stretched by a factor (slower / faster performance);
* ``spatial_scale``: landmarks scaled about the hand's wrist (hand size / distance);
* ``jitter``: Gaussian landmark noise (tracking noise);
* ``drop``: random frame loss (lower effective frame rate).

Augmented records carry ``"augmented": [...]`` and must never be reported as human evidence;
``guard`` refuses records from a holdout.
"""

from __future__ import annotations

import copy
import random

MIRROR_LABELS = {
    "intended_left": "intended_right",
    "intended_right": "intended_left",
    "circle_cw": "circle_ccw",
    "circle_ccw": "circle_cw",
    "double_fist_left": "double_fist_right",
    "double_fist_right": "double_fist_left",
}
MIRROR_HAND = {"Left": "Right", "Right": "Left", "left": "right", "right": "left"}


class AugmentError(ValueError):
    pass


def guard(meta: dict) -> None:
    if meta.get("role") == "holdout" or meta.get("holdout_id"):
        raise AugmentError("independent evaluation data is never augmented")


def _tag(rec: dict, name: str) -> dict:
    rec["augmented"] = [*rec.get("augmented", []), name]
    return rec


def mirror(records: list[dict], labels: list[str]) -> tuple[list[dict], list[str]]:
    out = []
    for r in records:
        n = _tag(copy.deepcopy(r), "mirror")
        for h in n.get("hands", []):
            h["lm"] = [[1.0 - p[0], *p[1:]] for p in h["lm"]]
            if h.get("world"):
                h["world"] = [[-p[0], *p[1:]] for p in h["world"]]
            h["handedness"] = MIRROR_HAND.get(h["handedness"], h["handedness"])
        out.append(n)
    return out, [MIRROR_LABELS.get(label, label) for label in labels]


def time_scale(
    records: list[dict], labels: list[str], factor: float
) -> tuple[list[dict], list[str]]:
    if not 0.25 <= factor <= 4.0:
        raise AugmentError("time scale outside a plausible human range")
    t0 = records[0]["capture_ns"] if records else 0
    out = []
    for r in records:
        n = _tag(copy.deepcopy(r), f"time_scale:{factor}")
        n["capture_ns"] = t0 + int((r["capture_ns"] - t0) * factor)
        out.append(n)
    return out, list(labels)


def spatial_scale(
    records: list[dict], labels: list[str], factor: float
) -> tuple[list[dict], list[str]]:
    if not 0.5 <= factor <= 2.0:
        raise AugmentError("spatial scale outside a plausible range")
    out = []
    for r in records:
        n = _tag(copy.deepcopy(r), f"spatial_scale:{factor}")
        for h in n.get("hands", []):
            wx, wy = h["lm"][0][0], h["lm"][0][1]
            h["lm"] = [
                [wx + (p[0] - wx) * factor, wy + (p[1] - wy) * factor, *p[2:]] for p in h["lm"]
            ]
        out.append(n)
    return out, list(labels)


def jitter(
    records: list[dict], labels: list[str], sigma: float, seed: int = 1
) -> tuple[list[dict], list[str]]:
    rng = random.Random(seed)
    out = []
    for r in records:
        n = _tag(copy.deepcopy(r), f"jitter:{sigma}")
        for h in n.get("hands", []):
            h["lm"] = [
                [p[0] + rng.gauss(0, sigma), p[1] + rng.gauss(0, sigma), *p[2:]] for p in h["lm"]
            ]
        out.append(n)
    return out, list(labels)


def drop(
    records: list[dict], labels: list[str], share: float, seed: int = 1
) -> tuple[list[dict], list[str]]:
    rng = random.Random(seed)
    out = [_tag(copy.deepcopy(r), f"drop:{share}") for r in records if rng.random() >= share]
    return out, list(labels)
