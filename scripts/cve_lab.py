# ruff: noqa: E501 - report lines
"""Brief 016A (M158): the CVE research lab - reproducible comparison of recognition candidates.

One command runs every selected candidate on identical inputs and writes a self-describing
result (code revision, dataset hashes, configuration, environment, evaluation rules):

    python scripts/cve_lab.py --set dev-all --candidates production,phase_lifecycle \\
        --degrade recorded,fps15,dup15 --json reports/b16a/lab_dev.json
    python scripts/cve_lab.py --scenarios --candidates production,phase_lifecycle

Inputs:
* ``--set`` names an explicit list of development landmark recordings (``SETS``); ``--recording``
  adds files. **Protected recordings are refused**: anything under ``recordings/holdout`` or with
  "holdout" in its name, and any research recording whose ``dataset.json`` role is ``holdout``.
* ``--scenarios``: the synthetic motion-lifecycle scenarios (``research.trajectories``),
  scored at movement level against their exact ground truth. Never physical evidence.

Scores on recordings (development data, the Director's prompted sessions):
* **segment level**, the benchmark's own rules (``benchmark_motion.py``: expected count per
  prompt, correct / wrong (opposite) / extra / other, events in negative segments);
* **movement level** with weak labels (``research.strokes``): each directional event is matched
  to the physical movement it belongs to - a stroke (correct or duplicate) or a natural return
  (a misread return, the phase-lock error) - and the longest phase-lock run is reported.

Degradations (engineering checks, not physical evidence): ``fps15``/``fps20``/``drop10``/``jitter``
as in ``benchmark_motion.py``; ``dup15`` - every second frame repeats the previous frame's
landmarks with its own timestamp (15 unique fps delivered at 30, the Brief 015.2 evening camera).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from benchmark_motion import SHORT, Cell, Table, degrade, kind_of  # noqa: E402
from evaluate_gestures import MIN_SEGMENT_FRAMES, expectation_for, load, tracking_of  # noqa: E402
from interactive_scrolling.gestures.recognizers import OPPOSITE as G_OPPOSITE  # noqa: E402
from interactive_scrolling.gestures.recognizers import RecognizerOptions  # noqa: E402
from interactive_scrolling.gestures.types import GestureType  # noqa: E402
from interactive_scrolling.research.lab import (  # noqa: E402
    MATCH_RULES,
    MovementScore,
    ProductionCandidate,
    evaluate_scenarios,
    match_movements,
)
from interactive_scrolling.research.lifecycle import PhaseLifecycle  # noqa: E402
from interactive_scrolling.research.strokes import label_segment  # noqa: E402
from interactive_scrolling.research.trajectories import catalog  # noqa: E402

REC = ROOT / "recordings"
SETS = {
    "frozen4": [
        "gestures_20261126_053533.json",
        "gestures_20261126_054657.json",
        "gestures_s5_left_20261127_135337.json",
        "gestures_s5_right_20261127_135040.json",
    ],
    "s13": ["gestures_s13_right_20261130_073634.json", "gestures_s13_left_20261130_074120.json"],
}
SETS["dev-all"] = SETS["frozen4"] + SETS["s13"]

CANDIDATES = {
    "production": lambda: ProductionCandidate(),
    "production_arbiter": lambda: ProductionCandidate(
        options=RecognizerOptions(arbiter=True), name="production_arbiter"
    ),
    "phase_lifecycle": lambda: PhaseLifecycle(),
}
GESTURE_OF = {
    "up": GestureType.INDEX_SWIPE_UP,
    "down": GestureType.INDEX_SWIPE_DOWN,
    "left": GestureType.INDEX_SWIPE_LEFT,
    "right": GestureType.INDEX_SWIPE_RIGHT,
}
EVAL_RULES = {
    "segment": "benchmark_motion.score (Brief 006)",
    "movement": MATCH_RULES,
    "version": 1,
}


def parametrized(spec: str):  # type: ignore[no-untyped-def]
    """``phase_lifecycle:rephase_threshold=1e9,first_prior=4`` - a candidate with changed
    parameters (separate candidates with ``;`` in ``--candidates`` when specs contain commas)."""
    from dataclasses import fields, replace

    from interactive_scrolling.research.lifecycle import LifecycleParams

    base, _, rest = spec.partition(":")
    if base != "phase_lifecycle":
        raise SystemExit(f"parameters are supported for phase_lifecycle only, not {base}")
    known = {f.name: f.type for f in fields(LifecycleParams)}
    values = {}
    for item in filter(None, rest.split(",")):
        key, _, value = item.partition("=")
        if key not in known:
            raise SystemExit(f"unknown parameter {key}; known: {sorted(known)}")
        values[key] = float(value) if key != "disengage_frames" else int(float(value))
    params = replace(LifecycleParams(), **values)
    return lambda: PhaseLifecycle(params)


class ProtectedDataError(RuntimeError):
    pass


def guard(path: Path) -> None:
    text = str(path).replace("\\", "/").lower()
    if "/holdout" in text or "holdout" in path.name.lower():
        raise ProtectedDataError(f"{path} is a protected holdout recording; the lab never opens it")
    manifest = path.parent / "dataset.json"
    if manifest.is_file():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        for rec in data.get("recordings", []):
            if rec.get("id") == path.name and rec.get("role") == "holdout":
                raise ProtectedDataError(f"{path} has the holdout role in {manifest}")


def degrade_frames(frames: list[dict], how: str) -> list[dict]:
    if how == "recorded":
        return frames
    if how == "dup15":
        out = []
        for i, f in enumerate(frames):
            out.append({**f, "hands": frames[i - 1]["hands"]} if i % 2 == 1 else f)
        return out
    return degrade(frames, how)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def environment() -> dict:
    import cv2
    import mediapipe
    import numpy

    try:
        rev = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT
        ).stdout.strip()
        dirty = bool(
            subprocess.run(
                ["git", "status", "--porcelain", "--", "src", "scripts"],
                capture_output=True,
                text=True,
                cwd=ROOT,
            ).stdout.strip()
        )
    except OSError:
        rev, dirty = "unknown", True
    return {
        "code_revision": rev,
        "uncommitted_changes": dirty,
        "python": sys.version.split()[0],
        "numpy": numpy.__version__,
        "opencv": cv2.__version__,
        "mediapipe": mediapipe.__version__,
        "platform": platform.platform(),
        "processor": platform.processor(),
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def run_recording(candidate, frames: list[dict], mirror: bool):  # type: ignore[no-untyped-def]
    """Events per (segment, label), timing per segment, and frame cost."""
    candidate.reset()
    events: dict[tuple[int, str], list] = defaultdict(list)
    seg_frames: dict[tuple[int, str], list[dict]] = defaultdict(list)
    t0 = time.perf_counter()
    for f in frames:
        key = (f["segment"], f["label"])
        seg_frames[key].append(f)
        events[key].extend(candidate.update(tracking_of(f, mirror)))
    cost_ms = (time.perf_counter() - t0) * 1000 / max(1, len(frames))
    return events, seg_frames, cost_ms


def score_segments(events, seg_frames, table: Table, name: str, mirror: bool) -> None:  # type: ignore[no-untyped-def]
    """``benchmark_motion.score`` rules, on LabEvents of any candidate."""
    for (index, label), evs in sorted(events.items()):
        frames = seg_frames[(index, label)]
        if label == "transition" or label.startswith("calib_") or len(frames) < MIN_SEGMENT_FRAMES:
            continue
        e = expectation_for(label, mirror, any_pose=True)
        if e is None:
            continue
        got = Counter(GESTURE_OF.get(ev.gesture) or GestureType(ev.gesture) for ev in evs)
        if e.gesture is None:
            table.negative_seconds += (frames[-1]["t_ns"] - frames[0]["t_ns"]) / 1e9
            for g, n in got.items():
                if g in e.allowed:
                    n = max(0, n - 1)
                if n:
                    table.negative_events[f"{label}:{SHORT.get(g, g.value)}"] += n
            continue
        wanted = {e.gesture: e.count, **dict(e.also)}
        for g, n in wanted.items():
            cell = Cell(expected=n, segments=1)
            cell.correct = min(got[g], n)
            cell.extra = max(0, got[g] - n)
            if g in G_OPPOSITE and G_OPPOSITE[g] not in wanted:
                cell.wrong = got[G_OPPOSITE[g]]
            row = (
                f"{kind_of(label)} {SHORT[g]}"
                if len(wanted) == 1
                else f"{kind_of(label)} reversal {SHORT[g]}"
            )
            table.rows[row].add(cell)
        others = sum(
            n
            for g, n in got.items()
            if g not in wanted
            and not (g in G_OPPOSITE and G_OPPOSITE[g] in wanted and len(wanted) == 1)
            and g not in e.allowed
        )
        first = next(iter(wanted))
        table.rows[
            f"{kind_of(label)} {SHORT[first]}"
            if len(wanted) == 1
            else f"{kind_of(label)} reversal {SHORT[first]}"
        ].other += others


def score_movements(events, seg_frames, mirror: bool) -> MovementScore:  # type: ignore[no-untyped-def]
    total = MovementScore()
    for (index, label), evs in sorted(events.items()):
        e = expectation_for(label, mirror, any_pose=True)
        if e is None or e.gesture is None or e.also or e.gesture not in SHORT:
            continue  # single-direction prompts only: reversals have no direction-only labels
        direction = SHORT[e.gesture]
        if direction not in GESTURE_OF:
            continue
        frames = seg_frames[(index, label)]
        if len(frames) < MIN_SEGMENT_FRAMES:
            continue
        moves = label_segment(frames, direction)
        total.add(match_movements(moves, list(evs)))
    return total


def run_sessions(dirs: list[Path], names: list[str], degrade_spec: str) -> dict:
    """Brief 016 research sessions (``research.sessions``): movement-level scores for the
    ``direction`` prompts, false commands during ``negative`` prompts; ``ambiguous`` and other
    tasks are excluded here (circles: ``scripts/circle_lab_016.py``)."""
    from interactive_scrolling.research.sessions import load_session, task_of

    loaded = []
    for d in dirs:
        meta, frames = load_session(d)  # refuses holdout sessions
        loaded.append((d, meta, frames))
    out: dict = {
        "sessions": [
            {"id": d.name, "frames": len(f), "role": m.get("role"), "purpose": m.get("purpose")}
            for d, m, f in loaded
        ]
    }
    for how in [x.strip() for x in degrade_spec.split(",") if x.strip()]:
        per: dict = {}
        for n in names:
            moves, negatives, negative_s = MovementScore(), 0, 0.0
            for _, _, frames in loaded:
                events, segs, _ = run_recording(CANDIDATES[n](), degrade_frames(frames, how), False)
                for key, seg in segs.items():
                    task = task_of(key[1])
                    if task.kind == "direction" and len(seg) >= MIN_SEGMENT_FRAMES:
                        moves.add(match_movements(label_segment(seg, task.value), events[key]))
                    elif task.kind == "negative":
                        negatives += sum(
                            e.gesture in ("up", "down", "left", "right") for e in events[key]
                        )
                        negative_s += (seg[-1]["t_ns"] - seg[0]["t_ns"]) / 1e9
            per[n] = {
                "movements": moves.as_dict(),
                "negative_commands": negatives,
                "negative_seconds": round(negative_s, 1),
            }
            m = per[n]["movements"]
            print(
                f"  SESSIONS {how:9s} {n:20s} strokes {m['correct']}/{m['intended']}  misread returns {m['return_misread']}  lock {m['phase_lock_run']}  false in negatives {negatives} ({negative_s:.0f} s)"
            )
        out[how] = per
    return out


def prompt_events(dirs: list[Path], factory) -> list[dict]:  # type: ignore[no-untyped-def]
    """Run one candidate per session (a fresh one each, from ``factory``) and count its events
    per prompt: ``session``, ``segment``, ``label``, ``task``, ``repetitions`` (what the prompt
    asked for, when its text names a count) and ``events`` (gesture name -> count). Frames
    before the first prompt form a ``setup`` row. Holdout sessions are refused."""
    from interactive_scrolling.research.sessions import (
        SETUP_LABEL,
        load_session,
        session_prompts,
        task_of,
    )

    rows: list[dict] = []
    for d in dirs:
        _, frames = load_session(d)
        prompts = [
            {"segment": -1, "label": SETUP_LABEL, "repetitions": None},
            *session_prompts(d),
        ]
        candidate = factory()
        counted: dict[int, Counter] = defaultdict(Counter)
        for f in frames:
            for e in candidate.update(tracking_of(f, False)):
                counted[f["segment"]][e.gesture] += 1
        for p in prompts:
            rows.append(
                {
                    "session": d.name,
                    "segment": p["segment"],
                    "label": p["label"],
                    "task": task_of(p["label"]).kind,
                    "repetitions": p["repetitions"],
                    "events": dict(counted.get(p["segment"], {})),
                }
            )
    return rows


def prompt_summary(rows: list[dict], wanted: dict[str, str]) -> dict:
    """Per prompt label: prompts, repetitions asked for, events of the wanted gesture
    (``wanted`` maps a label to the gesture its prompt asks for) and other events. Events
    during prompts that want none of them are listed as ``unexpected`` (false events)."""
    per: dict[str, dict] = {}
    for r in rows:
        want = wanted.get(r["label"])
        s = per.setdefault(
            r["label"],
            {"prompts": 0, "asked": 0, "found": 0, "other": 0, "unexpected": 0},
        )
        s["prompts"] += 1
        s["asked"] += r["repetitions"] or 0
        for gesture, n in r["events"].items():
            if want is None:
                s["unexpected"] += n
            elif gesture == want:
                s["found"] += n
            else:
                s["other"] += n
    return per


def table_summary(table: Table) -> dict:
    tot, finger = Cell(), Cell()
    for row, cell in table.rows.items():
        tot.add(cell)
        if row.startswith(("finger", "repeat")) and not row.endswith(("heart", "stop")):
            finger.add(cell)
    return {
        "finger_rows": {k: getattr(finger, k) for k in ("expected", "correct", "wrong", "extra")},
        "expected": tot.expected,
        "correct": tot.correct,
        "wrong": tot.wrong,
        "extra": tot.extra,
        "other": tot.other,
        "recall": round(tot.correct / tot.expected, 3) if tot.expected else None,
        "negative_events": sum(table.negative_events.values()),
        "negative_seconds": round(table.negative_seconds, 1),
        "rows": {k: vars(v) for k, v in sorted(table.rows.items())},
    }


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--set", choices=sorted(SETS), help="named development recording set")
    ap.add_argument("--recording", action="append", default=[], type=Path)
    ap.add_argument(
        "--scenarios", action="store_true", help="run the synthetic lifecycle scenarios"
    )
    ap.add_argument("--candidates", default="production,phase_lifecycle")
    ap.add_argument("--degrade", default="recorded")
    ap.add_argument(
        "--session",
        action="append",
        default=[],
        type=Path,
        help="a Brief 016 research-recorder folder (D016-xx); holdout sessions are refused",
    )
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    names = [
        c.strip()
        for c in args.candidates.split(";" if ";" in args.candidates else ",")
        if c.strip()
    ]
    for n in names:
        if ":" in n and n not in CANDIDATES:
            CANDIDATES[n] = parametrized(n)
    unknown = [n for n in names if n not in CANDIDATES]
    if unknown:
        ap.error(f"unknown candidate(s) {unknown}; known: {sorted(CANDIDATES)}")
    result: dict = {
        "environment": environment(),
        "evaluation_rules": EVAL_RULES,
        "candidates": names,
    }
    if args.scenarios:
        scen = catalog()
        result["scenarios"] = evaluate_scenarios(scen, {n: CANDIDATES[n] for n in names})
        result["scenario_assumptions"] = list(scen[0].assumptions)
        print("SYNTHETIC scenarios (movement level; never physical evidence)")
        for n in names:
            t = result["scenarios"][n]["TOTAL"]
            print(
                f"  {n:20s} correct {t['correct']}/{t['intended']}  misread returns {t['return_misread']}  false {t['false_commands']}  dup {t['duplicates']}  longest lock {t['phase_lock_run']}  latency p50/p95 {t['latency_p50_s']}/{t['latency_p95_s']} s"
            )
    paths = [REC / p for p in SETS.get(args.set, [])] + list(args.recording)
    if paths:
        for p in paths:
            guard(p)
        result["dataset"] = [{"file": p.name, "sha256": sha256(p)} for p in paths]
        result["recordings"] = {}
        for how in [d.strip() for d in args.degrade.split(",") if d.strip()]:
            per: dict = {}
            for n in names:
                table, moves = Table(), MovementScore()
                cost = []
                for p in paths:
                    frames = degrade_frames(load(p), how)
                    mirror = False
                    events, segs, ms = run_recording(CANDIDATES[n](), frames, mirror)
                    cost.append(ms)
                    score_segments(events, segs, table, p.name, mirror)
                    moves.add(score_movements(events, segs, mirror))
                per[n] = {
                    "segments": table_summary(table),
                    "movements": moves.as_dict(),
                    "ms_per_frame": round(sum(cost) / len(cost), 3),
                }
            result["recordings"][how] = per
            print(f"\n== {how} ({len(paths)} development recordings; prompts are weak labels)")
            print(
                f"  {'candidate':20s} {'seg correct':>12s} {'wrong':>6s} {'extra':>6s} {'neg ev':>7s} | {'strokes hit':>11s} {'misread ret':>11s} {'dup':>4s} {'lock':>5s} {'lat p50/p95':>12s} | ms/frame"
            )
            for n in names:
                s, m = per[n]["segments"], per[n]["movements"]
                fr = s["finger_rows"]
                print(
                    f"  {n:20s} {s['correct']:>5d}/{s['expected']:<6d} {s['wrong']:>6d} {s['extra']:>6d} {s['negative_events']:>7d} | finger {fr['correct']}/{fr['expected']} wrong {fr['wrong']} | {m['correct']:>5d}/{m['intended']:<5d} {m['return_misread']:>11d} {m['duplicates']:>4d} {m['phase_lock_run']:>5d} {str(m['latency_p50_s']) + '/' + str(m['latency_p95_s']):>12s} | {per[n]['ms_per_frame']}"
                )
    if args.session:
        result["sessions"] = run_sessions(args.session, names, args.degrade)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        print(f"\nwritten {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
