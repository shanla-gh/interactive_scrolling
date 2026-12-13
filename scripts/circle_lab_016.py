# ruff: noqa: E501 - report lines
"""Brief 016A (M159): circular-gesture candidate - synthetic sensitivity, real-data specificity.

1. Synthetic circles (clockwise / counter-clockwise, circles and ellipses, three speeds, two
   sizes, finger and whole-hand variants, two revolutions each): events per revolution.
2. Synthetic negatives: rhythmic swipes with returns, half circles, a 120-degree arc.
3. Arbitration: how many directional swipes the **production** engine emits while a pointing
   hand draws circles (what a circle gesture would collide with today).
4. Real development recordings (no circles were performed in them): every circle event is a
   false circle - specificity on genuine ordinary movement and swipes.

    python scripts/circle_lab_016.py --json reports/b16a/circle_lab.json

Synthetic results are about the logic only; sensitivity on real circles needs Brief 016B data.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from cve_lab import (  # noqa: E402
    REC,
    SETS,
    environment,
    guard,
    prompt_events,
    prompt_summary,
    sha256,
)
from evaluate_gestures import load, tracking_of  # noqa: E402
from interactive_scrolling.research.circle import (  # noqa: E402
    CircleParams,
    CircleRecognizer,
    circle_path,
)
from interactive_scrolling.research.lab import (  # noqa: E402
    ProductionCandidate,
    run_frames,
    run_scenario,
)
from interactive_scrolling.research.synthetic_hand import (  # noqa: E402
    OPEN,
    POINTING,
    H,
    W,
    make_observation,
)
from interactive_scrolling.research.trajectories import Scenario, rhythmic  # noqa: E402

FPS = 30.0
PARAMS: dict = {}
PALM = 95.0


def path_frames(position, seconds: float, pose=POINTING):  # type: ignore[no-untyped-def]
    out = []
    for i in range(int(seconds * FPS)):
        t = i / FPS
        out.append(
            (1_000_000_000 + int(t * 1e9), (make_observation(pose, position(t), PALM),), W, H)
        )
    return out


def circles() -> list[dict]:
    cases = []
    for variant, pose in (("fingertip", POINTING), ("palm", OPEN)):
        for cw in (True, False):
            for per_turn in (0.6, 1.0, 1.5):
                for radius in (0.6, 1.2):
                    for aspect in (1.0, 1.6):
                        r = (radius * PALM, radius * PALM / aspect)
                        cases.append(
                            {
                                "variant": variant,
                                "clockwise": cw,
                                "s_per_turn": per_turn,
                                "radius_palms": radius,
                                "aspect": aspect,
                                "frames": path_frames(
                                    circle_path((640, 400), r, per_turn, 2.0, cw),
                                    0.6 + 2 * per_turn + 0.8,
                                    pose,
                                ),
                            }
                        )
    return cases


def evaluate_sessions(dirs, factory, wanted, title, json_path) -> int:  # type: ignore[no-untyped-def]
    """Brief 016 sessions: per prompt label, the repetitions asked for, the candidate's events of
    the wanted gesture, its other events, its events during prompts that want none (false), and
    what production emitted during the same prompts (arbitration)."""
    rows = prompt_events(dirs, factory)
    production = prompt_events(dirs, ProductionCandidate)
    cand = prompt_summary(rows, wanted)
    prod = prompt_summary(production, {})
    print(f"{title}: {len(dirs)} session(s)")
    print(
        f"{'prompt label':24s} {'prompts':>7s} {'asked':>6s} {'found':>6s} {'other':>6s} {'false':>6s}   production events"
    )
    for label in sorted(cand):
        c, p = cand[label], prod[label]
        print(
            f"{label:24s} {c['prompts']:7d} {c['asked']:6d} {c['found']:6d} {c['other']:6d} {c['unexpected']:6d}   {p['unexpected']}"
        )
    if json_path:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(
            json.dumps(
                {
                    "environment": environment(),
                    "sessions": [d.name for d in dirs],
                    "candidate": {"rows": rows, "per_label": cand},
                    "production": {"rows": production, "per_label": prod},
                },
                indent=1,
            ),
            encoding="utf-8",
        )
        print(f"written {json_path}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path)
    ap.add_argument(
        "--session",
        type=Path,
        action="append",
        default=[],
        help="evaluate on Brief 016 research session folders instead (repeatable; holdouts refused)",
    )
    ap.add_argument(
        "--point", default="fingertip", choices=["fingertip", "palm"], help="with --session"
    )
    ap.add_argument("--circularity", type=float, default=0.0, help="min_circularity (0 = v1)")
    ap.add_argument("--flow", type=float, default=0.0, help="min_flow (0 = off)")
    ap.add_argument("--min-radius", type=float, default=0.3, help="min_radius_palms (v1 0.3)")
    args = ap.parse_args()
    global PARAMS
    PARAMS = {
        "min_circularity": args.circularity,
        "min_radius_palms": args.min_radius,
        "min_flow": args.flow,
    }
    if args.session:
        return evaluate_sessions(
            args.session,
            lambda: CircleRecognizer(CircleParams(point=args.point, **PARAMS)),
            {"circle_cw": "circle_cw", "circle_ccw": "circle_ccw"},
            "CIRCLE on sessions",
            args.json,
        )
    result: dict = {
        "environment": environment(),
        "dataset": [{"file": n, "sha256": sha256(REC / n)} for n in SETS["dev-all"]],
        "params": PARAMS,
        "synthetic_positive": [],
        "synthetic_negative": {},
        "arbitration": {},
        "real_specificity": {},
    }
    ok = total = wrong_dir = 0
    swipes_during = 0
    for case in circles():
        rec = CircleRecognizer(CircleParams(point=case["variant"], **PARAMS))
        events = run_frames(rec, case["frames"])
        want = "circle_cw" if case["clockwise"] else "circle_ccw"
        hits = sum(e.gesture == want for e in events)
        wrong_dir += sum(e.gesture.startswith("circle") and e.gesture != want for e in events)
        total += 1
        ok += hits == 2
        prod = (
            run_frames(ProductionCandidate(), case["frames"])
            if case["variant"] == "fingertip"
            else []
        )
        swipes = [e.gesture for e in prod if e.gesture in ("up", "down", "left", "right")]
        swipes_during += len(swipes)
        frames = case.pop("frames")
        result["synthetic_positive"].append(
            {
                **case,
                "events": [e.gesture for e in events],
                "production_swipes": swipes,
                "frames": len(frames),
            }
        )
    print(
        f"SYNTHETIC circles: exactly 2 events for 2 revolutions in {ok}/{total} cases; wrong rotation {wrong_dir}"
    )
    finger_cases = [c for c in result["synthetic_positive"] if c["variant"] == "fingertip"]
    print(
        f"ARBITRATION: production emitted {swipes_during} directional swipes during {len(finger_cases)} finger-circle clips ({2 * len(finger_cases)} revolutions)"
    )
    result["arbitration"] = {"finger_clips": len(finger_cases), "production_swipes": swipes_during}
    negatives = {
        "rhythmic_up_x6": Scenario("n1", "", rhythmic("up", 6)),
        "rhythmic_left_x6": Scenario("n2", "", rhythmic("left", 6)),
    }
    for name, sc in negatives.items():
        for variant in ("fingertip", "palm"):
            ev = run_scenario(sc, CircleRecognizer(CircleParams(point=variant, **PARAMS)))
            result["synthetic_negative"][f"{name}/{variant}"] = len(ev)
    for name, turns in (("half_circle", 0.5), ("arc_120", 1 / 3), ("three_quarter", 0.75)):
        frames = path_frames(circle_path((640, 400), (110, 110), 1.0, turns, True), 2.5)
        for variant in ("fingertip", "palm"):
            ev = run_frames(CircleRecognizer(CircleParams(point=variant, **PARAMS)), frames)
            result["synthetic_negative"][f"{name}/{variant}"] = len(ev)
    print("SYNTHETIC negatives (events, want 0):", result["synthetic_negative"])
    seconds = 0.0
    for variant in ("fingertip", "palm"):
        false = []
        seconds = 0.0
        for name in SETS["dev-all"]:
            path = REC / name
            guard(path)
            frames = load(path)
            seconds += (frames[-1]["t_ns"] - frames[0]["t_ns"]) / 1e9
            rec = CircleRecognizer(CircleParams(point=variant, **PARAMS))
            for f in frames:
                for e in rec.update(tracking_of(f, False)):
                    false.append(
                        {
                            "recording": name,
                            "label": f["label"],
                            "event": e.gesture,
                            "reason": e.reason,
                        }
                    )
        result["real_specificity"][variant] = {
            "seconds": round(seconds, 1),
            "false_circles": len(false),
            "where": false,
        }
        print(
            f"REAL development recordings ({seconds / 60:.1f} min, no circles performed): {variant} variant {len(false)} false circles"
        )
        for item in false[:12]:
            print(
                f"     {item['recording'][9:30]:22s} {item['label']:26s} {item['event']:10s} {item['reason']}"
            )
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(f"written {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
