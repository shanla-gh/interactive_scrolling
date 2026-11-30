# ruff: noqa: E501 - research tool: long result-print lines
"""Brief 014 motion evaluation: one fixed set of scoring rules for every candidate engine.

A *candidate* is a function ``frames -> list[Event]`` (the shipped GestureEngine with some
settings, or an experimental recognizer). Every candidate is scored by the same rules:

* Segments come from the recording's labels; ``transition`` and ``calib_*`` segments and
  segments shorter than ``MIN_SEGMENT_FRAMES`` are not scored (unchanged from Brief 006).
* Positive segment with expectation ``gesture x n`` (and ``also`` for reversals): for each
  wanted gesture ``correct = min(events, n)``, ``duplicates = max(0, events - n)``; events of
  the opposite direction (when the opposite is not wanted) are ``wrong``; any other event is
  ``other``.
* Negative segments (``neg_*``, ``b13_small_up_no_command_x4``): every event is a false
  recognition, except one event of a pose the segment explicitly allows.
* Per-direction **recall** = correct / expected over all positive segments; per-direction
  **precision** = correct / all events of that direction in scored segments (positive and
  negative). Events are engine *recognitions* (what would be dispatched in Live mode); they
  are not browser actions.
* Latency per recognized directional event: ``duration`` (stroke start to the moment the
  stroke qualified) and ``decision delay`` (qualified to confirmation), both from frame
  timestamps; ``confirm`` = their sum.

Usage:
    python scripts/motion_eval_014.py --set dev14 --profile default --json out.json
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from evaluate_gestures import MIN_SEGMENT_FRAMES, expectation_for, tracking_of  # noqa: E402
from interactive_scrolling.config.settings import GestureSettings  # noqa: E402
from interactive_scrolling.gestures.engine import GestureEngine  # noqa: E402
from interactive_scrolling.gestures.recognizers import OPPOSITE, RecognizerOptions  # noqa: E402
from interactive_scrolling.gestures.types import GestureType  # noqa: E402
from interactive_scrolling.motion.analyzer import MotionAnalyzer  # noqa: E402

G = GestureType
DIRS = {
    G.INDEX_SWIPE_UP: "up",
    G.INDEX_SWIPE_DOWN: "down",
    G.INDEX_SWIPE_LEFT: "left",
    G.INDEX_SWIPE_RIGHT: "right",
}
REC = ROOT / "recordings"
SETS = {
    # Brief 014 development data: the two Brief 013 sessions (right and left hand).
    "dev14": [
        REC / "gestures_s13_right_20261130_073634.json",
        REC / "gestures_s13_left_20261130_074120.json",
    ],
    # The historical development set of Briefs 006-013 (regression only).
    "hist": [
        REC / "gestures_20261126_053533.json",
        REC / "gestures_20261126_054657.json",
        REC / "gestures_s5_left_20261127_135337.json",
        REC / "gestures_s5_right_20261127_135040.json",
    ],
    # Independent evaluation: used ONCE, after the candidate and these rules are frozen.
    "holdout": [REC / "holdout" / "holdout_H013-01_s13_right.json"],
}
NEGATIVE_LABELS = ("b13_small_up_no_command_x4",)
PERSONAL_FILE = (
    Path.home()
    / "AppData/Local/Packages/PythonSoftwareFoundation.Python.3.12_qbz5n2kfra8p0"
    / "LocalCache/Local/interactive_scrolling/settings.json"
)


@dataclass(frozen=True)
class Event:
    t_ns: int
    gesture: GestureType
    duration_s: float = 0.0
    decision_s: float = 0.0
    detector: str = ""


Candidate = Callable[[list[dict]], list[Event]]


def engine_candidate(
    settings: GestureSettings,
    options: RecognizerOptions | None = None,
    profile=None,  # type: ignore[no-untyped-def]
) -> Candidate:
    def run(frames: list[dict]) -> list[Event]:
        analyzer = MotionAnalyzer()
        engine = GestureEngine(settings, options or RecognizerOptions(), profile=profile)
        out = []
        for frame in frames:
            tracking = tracking_of(frame, False)
            for ev in engine.update(tracking, analyzer.update(tracking)).events:
                out.append(
                    Event(
                        frame["t_ns"],
                        ev.gesture,
                        float(ev.duration_s or 0.0),
                        float(ev.decision_delay_s or 0.0),
                        str(getattr(ev, "detector", "") or ""),
                    )
                )
        return out

    return run


def personal_user():  # type: ignore[no-untyped-def]
    """The Director's saved settings (settings v6), parsed by the app's own store from a copy."""
    import shutil
    import tempfile

    from interactive_scrolling.storage.settings_store import SettingsStore

    # Parsed by the app's own store, from a copy (the Director's file is never written).
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "settings.json"
        shutil.copyfile(PERSONAL_FILE, copy)
        return SettingsStore(copy).load()


def personal_settings() -> GestureSettings:
    """The Director's saved gesture settings (settings v6, already bounded)."""
    return personal_user().gestures


PROFILES: dict[str, Callable[[], GestureSettings]] = {
    "default": GestureSettings,
    "personal": personal_settings,
    "finger": lambda: replace(GestureSettings(), control_style="finger"),
    "hybrid": lambda: replace(GestureSettings(), control_style="hybrid"),
}


@dataclass
class Score:
    rows: dict = field(default_factory=lambda: defaultdict(Counter))
    dir_expected: Counter = field(default_factory=Counter)
    dir_correct: Counter = field(default_factory=Counter)
    dir_events: Counter = field(default_factory=Counter)
    wrong: int = 0
    duplicates: int = 0
    other: int = 0
    negatives: Counter = field(default_factory=Counter)
    negative_s: float = 0.0
    durations: list = field(default_factory=list)
    decisions: list = field(default_factory=list)
    timelines: list = field(default_factory=list)
    aligned: Counter = field(default_factory=Counter)
    """Time-aligned scoring (see ``aligned_segment``)."""
    poses: Counter = field(default_factory=Counter)


def segments(frames: list[dict]):  # type: ignore[no-untyped-def]
    current, start = None, 0
    for i, f in enumerate([*frames, {"segment": None, "label": None}]):
        key = (f["segment"], f["label"])
        if key != current:
            if current is not None:
                yield current, start, i
            current, start = key, i


def score_recording(name: str, frames: list[dict], events: list[Event], s: Score) -> None:
    for (index, label), a, b in segments(frames):
        if label == "transition" or label.startswith("calib_") or b - a < MIN_SEGMENT_FRAMES:
            continue
        t0, t1 = frames[a]["t_ns"], frames[b - 1]["t_ns"]
        evs = [e for e in events if t0 <= e.t_ns <= t1]
        e = expectation_for(label, False, any_pose=True)
        if e is None:
            continue
        got = Counter(ev.gesture for ev in evs)
        timeline = {
            "rec": name,
            "seg": index,
            "label": label,
            "t0": t0,
            "events": [
                (round((ev.t_ns - t0) / 1e9, 2), ev.gesture.value[-5:], ev.detector) for ev in evs
            ],
        }
        if e.gesture is None or label in NEGATIVE_LABELS:
            s.negative_s += (t1 - t0) / 1e9
            for g, n in got.items():
                if g in e.allowed:
                    n = max(0, n - 1)
                if n:
                    s.negatives[f"{label}:{DIRS.get(g, g.value)}"] += n
                    if g in DIRS:
                        s.dir_events[g] += n
            timeline["kind"] = "negative"
            s.timelines.append(timeline)
            continue
        wanted = {e.gesture: e.count, **dict(e.also)}
        row = s.rows[label]
        for g, n in wanted.items():
            c = min(got[g], n)
            row["expected"] += n
            row["correct"] += c
            row["duplicates"] += max(0, got[g] - n)
            s.duplicates += max(0, got[g] - n)
            if g in DIRS:
                s.dir_expected[g] += n
                s.dir_correct[g] += c
            else:
                s.poses[f"{g.value} expected"] += n
                s.poses[f"{g.value} correct"] += c
        for g, n in got.items():
            if g in DIRS:
                s.dir_events[g] += n
            if g in wanted:
                continue
            if g in OPPOSITE and OPPOSITE[g] in wanted and len(wanted) == 1:
                row["wrong"] += n
                s.wrong += n
            else:
                row["other"] += n
                s.other += n
        for ev in evs:
            if ev.gesture in wanted and ev.gesture in DIRS:
                s.durations.append(ev.duration_s)
                s.decisions.append(ev.decision_s)
        if len(wanted) == 1:
            aligned_segment(frames, a, b, next(iter(wanted)), evs, s.aligned)
        timeline["kind"] = "positive"
        timeline["wanted"] = {DIRS.get(g, g.value): n for g, n in wanted.items()}
        s.timelines.append(timeline)


GT_MIN_PALMS = 0.8
"""Aligned ground truth: a prompted-direction fingertip movement of at least this many palm
lengths (the shipped default swipe distance) is one intended stroke."""
GT_TURN_PALMS = 0.3
"""A movement ends only when the fingertip reverses by this much (hysteresis), so small
wobbles inside one stroke do not split it."""
MATCH_AFTER_S = 0.5
"""An event belongs to a movement if it occurs between the movement's start and this long
after its end (the decision can come after the movement stopped)."""
AXIS_SIGN = {
    G.INDEX_SWIPE_UP: (1, -1),
    G.INDEX_SWIPE_DOWN: (1, 1),
    G.INDEX_SWIPE_LEFT: (0, 1),
    G.INDEX_SWIPE_RIGHT: (0, -1),
}


def aligned_segment(frames, a, b, wanted, evs, out: Counter) -> None:  # type: ignore[no-untyped-def]
    """Time-aligned scoring of one single-direction segment.

    The ground truth is the user's actual movements, not the prompt count (the Director often
    made more repetitions than prompted): every prompted-direction movement of the index
    fingertip of at least ``GT_MIN_PALMS`` is an intended stroke; opposite movements are
    returns. Each directional event is matched to the movement it occurred in. Counts:
    ``tp`` (first event on a stroke), ``dup`` (another event on the same stroke - a true
    duplicate), ``wrong`` (an event on a return movement), ``unmatched`` (an event outside any
    movement), ``missed`` (a stroke without an event)."""
    import statistics

    import numpy as np

    from motion_strokes_014 import palm_scale

    if wanted not in AXIS_SIGN:
        return
    axis, sign = AXIS_SIGN[wanted]
    w, h = frames[a]["w"], frames[a]["h"]
    ts, pos, sc = [], [], []
    for f in frames[a:b]:
        if not f["hands"]:
            continue
        lm = np.asarray(f["hands"][0]["lm"], dtype=float)
        ts.append(f["t_ns"])
        pos.append(lm[8][axis] * (w if axis == 0 else h))
        sc.append(palm_scale(lm, w, h))
    if len(ts) < 10:
        return
    from interactive_scrolling.gestures.cycle import MovementHistory

    scale = statistics.median(sc)
    hist = MovementHistory(GT_TURN_PALMS)
    for t, p in zip(ts, pos, strict=True):
        hist.update(t, p / scale)
    moves = list(hist.done) + ([hist.current] if hist.current and hist.current.sign else [])
    spans = [(m.t0, m.t1, {"sign": m.sign, "amp": m.amp}) for m in moves if m.sign]
    strokes = [sp for sp in spans if sp[2]["sign"] == sign and sp[2]["amp"] >= GT_MIN_PALMS]
    out["strokes"] += len(strokes)
    hit: Counter = Counter()
    for ev in evs:
        if ev.gesture not in AXIS_SIGN:
            continue
        ev_axis, ev_sign = AXIS_SIGN[ev.gesture]
        # Matched at the moment the stroke qualified, not when the (possibly delayed)
        # decision was emitted: a downward decision can come while the hand already returns.
        t = ev.t_ns - int(ev.decision_s * 1e9)
        home = [sp for sp in spans if sp[0] <= t <= sp[1] + int(MATCH_AFTER_S * 1e9)]
        if not home:
            out["unmatched"] += 1
            continue
        inside = [x for x in home if x[0] <= t <= x[1]]
        # The movement under way when the event fired; else the one that ended last.
        sp = inside[-1] if inside else max(home, key=lambda x: x[1])
        if ev.gesture is wanted and sp in strokes:
            hit[id(sp)] += 1
            out["tp" if hit[id(sp)] == 1 else "dup"] += 1
        elif ev_axis == axis and ev_sign == -sign:
            out["wrong"] += 1
        else:
            out["other"] += 1
    out["missed"] += sum(1 for sp in strokes if hit[id(sp)] == 0)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round((c - r) / d, 3), round((c + r) / d, 3)


def pct(values: list[float], q: float) -> float | None:
    if not values:
        return None
    v = sorted(values)
    return round(v[min(len(v) - 1, int(q * (len(v) - 1) + 0.5))], 3)


def summarize(s: Score) -> dict:
    per_dir = {}
    for g, d in DIRS.items():
        exp, cor, ev = s.dir_expected[g], s.dir_correct[g], s.dir_events[g]
        per_dir[d] = {
            "expected": exp,
            "correct": cor,
            "recall": round(cor / exp, 3) if exp else None,
            "recall_95ci": wilson(cor, exp),
            "events": ev,
            "precision": round(cor / ev, 3) if ev else None,
        }
    confirm = [a + b for a, b in zip(s.durations, s.decisions, strict=True)]
    neg = sum(s.negatives.values())
    return {
        "expected": sum(s.dir_expected.values()),
        "correct": sum(s.dir_correct.values()),
        "wrong": s.wrong,
        "duplicates": s.duplicates,
        "other": s.other,
        "per_direction": per_dir,
        "negatives": neg,
        "negative_s": round(s.negative_s, 1),
        "negatives_per_min": round(neg / (s.negative_s / 60), 2) if s.negative_s else None,
        "negatives_by": dict(s.negatives),
        "poses": dict(s.poses),
        "rows": {k: dict(v) for k, v in sorted(s.rows.items())},
        "aligned": {
            **dict(s.aligned),
            "recall": round(s.aligned["tp"] / s.aligned["strokes"], 3)
            if s.aligned["strokes"]
            else None,
        },
        "latency_s": {
            name: {
                "n": len(vals),
                "median": pct(vals, 0.5),
                "p95": pct(vals, 0.95),
                "p99": pct(vals, 0.99),
                "max": round(max(vals), 3) if vals else None,
            }
            for name, vals in (
                ("duration", s.durations),
                ("decision", s.decisions),
                ("confirm", confirm),
            )
        },
    }


def load_frames(path: Path, degrade: str | None = None) -> list[dict]:
    frames = json.loads(path.read_text(encoding="utf-8"))["frames"]
    if degrade:
        import benchmark_motion as bm

        frames = bm.degrade(frames, degrade)
    return frames


def evaluate(
    candidate: Candidate, paths: list[Path], degrade: str | None = None
) -> tuple[dict, Score]:
    s = Score()
    for path in paths:
        frames = load_frames(path, degrade)
        score_recording(path.stem, frames, candidate(frames), s)
    return summarize(s), s


def line(name: str, r: dict) -> str:
    d = r["per_direction"]
    rec = " ".join(f"{k} {v['correct']}/{v['expected']}" for k, v in d.items())
    prec = " ".join(f"{v['precision']}" for v in d.values())
    lat = r["latency_s"]
    return (
        f"{name:44s} {r['correct']:3d}/{r['expected']:3d} | {rec} | prec {prec} | wrong {r['wrong']} "
        f"dup {r['duplicates']} other {r['other']} | neg {r['negatives']} in {r['negative_s']:.0f}s "
        f"| decision p50/p95 {lat['decision']['median']}/{lat['decision']['p95']} "
        f"confirm p95 {lat['confirm']['p95']}\n{'':44s} aligned: {r['aligned']}"
    )


HOLDOUT_SHA256 = "43aef23d3aeef97c45cd147497d493d8f288c1eb792cb611e7283288665296b7"
"""Recorded at inventory time (Brief 014, CP 104.2), before any analysis of its content."""
HOLDOUT_RESULT = ROOT / "reports" / "b14" / "holdout_H013-01.json"


def final_holdout() -> int:
    """CP 108.4: the one independent evaluation. Runs only on a clean, committed tree, once."""
    import hashlib
    import subprocess

    if HOLDOUT_RESULT.exists():
        print(f"refused: {HOLDOUT_RESULT} exists - the independent evaluation runs once")
        return 2
    dirty = subprocess.run(
        ["git", "status", "--porcelain", "--", "src", "scripts"],
        capture_output=True,
        text=True,
        cwd=ROOT,
        check=True,
    ).stdout.strip()
    if dirty:
        print("refused: uncommitted changes in src/ or scripts/ - freeze (commit) first")
        return 2
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT, check=True
    ).stdout.strip()
    path = SETS["holdout"][0]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != HOLDOUT_SHA256:
        print("refused: the held-out recording changed since the inventory")
        return 2
    results = {"commit": commit, "sha256": digest, "rules": "motion_eval_014 (prompt + aligned)"}
    for profile in ("default", "personal"):
        settings = PROFILES[profile]()
        prof = personal_user().calibration if profile == "personal" else None
        r, s = evaluate(engine_candidate(settings, RecognizerOptions(), prof), SETS["holdout"])
        r["timelines"] = s.timelines
        results[profile] = r
        print(line(f"H013-01 {profile}", r))
    HOLDOUT_RESULT.parent.mkdir(parents=True, exist_ok=True)
    HOLDOUT_RESULT.write_text(json.dumps(results, indent=1, default=str), encoding="utf-8")
    return 0


def main() -> int:
    if "--final-holdout" in sys.argv:
        return final_holdout()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--set", default="dev14", choices=[k for k in SETS if k != "holdout"])
    parser.add_argument("--profile", action="append", default=[])
    parser.add_argument("--degrade", action="append", default=[])
    parser.add_argument("--option", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("--setting", action="append", default=[], metavar="NAME=VALUE")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    opts = RecognizerOptions()
    for item in args.option:
        name, value = item.split("=", 1)
        cur = getattr(opts, name)
        val = value.lower() in ("1", "true") if isinstance(cur, bool) else type(cur)(value)
        opts = replace(opts, **{name: val})
    results = {}
    for profile in args.profile or list(PROFILES):
        settings = PROFILES[profile]()
        for item in args.setting:
            name, value = item.split("=", 1)
            settings = replace(settings, **{name: type(getattr(settings, name))(value)})
        # "personal" also carries the saved calibration profile (personal half-heart template),
        # exactly as the app builds its engine.
        profile_obj = personal_user().calibration if profile == "personal" else None
        cand = engine_candidate(settings, opts, profile_obj)
        for degrade in args.degrade or [None]:
            r, _ = evaluate(cand, SETS[args.set], degrade)
            key = f"{profile} | {degrade or 'recorded'}"
            results[key] = r
            print(line(key, r), flush=True)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
