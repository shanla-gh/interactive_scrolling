"""Brief 013 motion experiment lab: one table per candidate across settings and degradations.

Every configuration replays the four development recordings (one person; used for tuning in
earlier briefs, so this is DEVELOPMENT evidence, not independent validation) through the real
engine. Settings profiles:

* ``default``  - the shipped defaults;
* ``personal`` - the Director's saved Quick Calibration (up 0.79, down 0.5 palms, min speed
  1.2 palms/s), the configuration of the real failure sessions.

Degradations: recorded rate, 20 fps, 15 fps, 10 % frame loss (synthetic degradations of the
same recordings). Summary per configuration: correct / expected over all positive rows,
wrong-direction, extra (duplicates and returns), ordinary-activity events and the
finger-up / finger-down rows that contain the reported failure.

Usage: python scripts/motion_lab_013.py --candidate E0 --candidate E1 [--json out.json]
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import benchmark_motion as bm
from interactive_scrolling.config.settings import GestureSettings
from interactive_scrolling.gestures.recognizers import RecognizerOptions

ROOT = Path(__file__).resolve().parents[1]
DEVELOPMENT = (
    "gestures_20261126_053533.json",
    "gestures_20261126_054657.json",
    "gestures_s5_left_20261127_135337.json",
    "gestures_s5_right_20261127_135040.json",
)
"""The fixed development set of every Brief 013 experiment (a glob would silently add new
recordings, e.g. the Brief 013 session, and change the dataset). Score new recordings with
``benchmark_motion.py --holdout``."""
RECORDINGS = [ROOT / "recordings" / name for name in DEVELOPMENT]
PROFILES = {
    "default": {},
    "personal": {
        "swipe_min_speed_palms_s": 1.2,
        "swipe_up_distance_palms": 0.79,
        "swipe_down_distance_palms": 0.5,
        "swipe_horizontal_distance_palms": 0.8,
    },
}
CANDIDATES: dict[str, tuple[dict, dict]] = {
    # name: (settings changes, recognizer option changes)
    "E0 baseline (0.12.0b1)": ({}, {"partial_return": 0.0}),
    "E1 partial-stroke return memory 0.5": ({}, {"partial_return": 0.5}),
    "E1a partial 0.5, any pose (first attempt)": (
        {},
        {"partial_return": 0.5, "partial_pose_held": False},
    ),
    "E1b partial 0.5, pose held, all detectors": (
        {},
        {"partial_return": 0.5, "partial_finger_only": False},
    ),
    "E1 partial 0.35": ({}, {"partial_return": 0.35}),
    "E1 partial 0.65": ({}, {"partial_return": 0.65}),
    "E1 partial 0.5, reversal beyond 0.6": (
        {},
        {"partial_return": 0.5, "partial_reversal_beyond": 0.6},
    ),
}
DEGRADE = (None, "fps20", "fps15", "drop10")


def bounded(
    settings: GestureSettings, distance: float, speed: float, ratio: float
) -> GestureSettings:
    """E2: Quick Calibration results clamped to floors, and the two directions of the vertical
    axis within ``ratio`` of each other (the smaller one is raised)."""
    names = ("swipe_up_distance_palms", "swipe_down_distance_palms")
    values = {n: getattr(settings, n) or settings.swipe_min_distance_palms for n in names}
    values = {n: max(v, distance) for n, v in values.items()}
    hi = max(values.values())
    values = {n: max(v, hi / ratio) for n, v in values.items()}
    return replace(
        settings,
        **{n: round(v, 3) for n, v in values.items()},
        swipe_min_speed_palms_s=max(settings.swipe_min_speed_palms_s, speed),
    )


BOUNDS = {
    "E2a floors 0.65 palms / 1.6 palms/s, ratio 1.25": (0.65, 1.6, 1.25),
    "E2b speed floor 1.6 only": (0.0, 1.6, 99.0),
    "E2c distance floor 0.65 only": (0.65, 0.0, 99.0),
    "E2d ratio 1.25 only": (0.0, 0.0, 1.25),
    "E2e floors 0.7 / 1.8, ratio 1.2": (0.7, 1.8, 1.2),
    "E3 = E2e + E1c finger partial memory 0.5": (0.7, 1.8, 1.2),
    "E2f floors 0.6 / 1.6, ratio 1.2": (0.6, 1.6, 1.2),
    "E2g floor 0.5 (unchanged) / 1.5, ratio 1.2": (0.5, 1.5, 1.2),
    "E2h floor 0.5 (unchanged) / 1.2 (unchanged), ratio 1.2": (0.5, 1.2, 1.2),
    "E2i floor 0.5 (unchanged) / 1.8, ratio 1.2": (0.5, 1.8, 1.2),
    "SELECTED Motion 3.0 = E2i bounds + E1e partial memory": (0.5, 1.8, 1.2),
}
BOUND_OPTIONS = {
    "E3 = E2e + E1c finger partial memory 0.5": {"partial_return": 0.5},
    "E2i floor 0.5 (unchanged) / 1.8, ratio 1.2": {"partial_return": 0.0},
    "SELECTED Motion 3.0 = E2i bounds + E1e partial memory": {"partial_return": 0.5},
}


def _row(rows: dict, name: str) -> str:
    r = rows.get(name, {})
    return f"{r.get('correct', 0)}/{r.get('expected', 0)} w{r.get('wrong', 0)}"


def run(settings: GestureSettings, options: RecognizerOptions, degrade: str | None) -> dict:
    table = bm.Table()
    for path in RECORDINGS:
        frames = bm.load(path)
        if degrade:
            frames = bm.degrade(frames, degrade)
        bm.score(frames, settings, options, table, path.stem)
    with contextlib.redirect_stdout(io.StringIO()):
        result = bm.show("x", table)
    rows = result["rows"]
    pos = {k: v for k, v in rows.items()}
    out = {
        "correct": sum(v["correct"] for v in pos.values()),
        "expected": sum(v["expected"] for v in pos.values()),
        "wrong": sum(v["wrong"] for v in pos.values()),
        "extra": sum(v["extra"] for v in pos.values()),
        "negatives": sum(result["negatives"].values()),
        "negatives_by": dict(result["negatives"]),
        "negative_seconds": result["negative_seconds"],
        "finger_up": _row(rows, "finger up"),
        "finger_down": _row(rows, "finger down"),
        "confirm_s": result.get("confirm_s"),
        "confirm_all_s": sorted(round(x, 3) for x in table.confirm_s),
        "rows": rows,
    }
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--candidate", action="append", default=[])
    parser.add_argument("--profile", action="append", default=[])
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    all_names = list(CANDIDATES) + list(BOUNDS)
    names = [
        n for n in all_names if not args.candidate or any(n.startswith(c) for c in args.candidate)
    ]
    profiles = args.profile or list(PROFILES)
    results: dict = {}
    for name in names:
        s_changes, o_changes = CANDIDATES.get(name, ({}, BOUND_OPTIONS.get(name, {})))
        for profile in profiles:
            settings = replace(GestureSettings(), **{**PROFILES[profile], **s_changes})
            if name in BOUNDS:
                settings = bounded(settings, *BOUNDS[name])
            options = replace(RecognizerOptions(), **o_changes)
            for degrade in DEGRADE:
                r = run(settings, options, degrade)
                key = f"{name} | {profile} | {degrade or 'recorded'}"
                results[key] = r
                print(
                    f"{name:42s} {profile:8s} {degrade or 'recorded':8s} "
                    f"correct {r['correct']:3d}/{r['expected']:3d} wrong {r['wrong']:2d} "
                    f"extra {r['extra']:2d} neg {r['negatives']:2d} | up {r['finger_up']:7s} "
                    f"down {r['finger_down']:8s} | confirm {r['confirm_s']}",
                    flush=True,
                )
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
