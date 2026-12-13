# ruff: noqa: E501 - report lines
"""Brief 016A (M160): Double Fist candidate - synthetic sensitivity, arbitration, real specificity.

    python scripts/hand_state_lab_016.py --json reports/b16a/hand_state_lab.json

1. Synthetic clips (right and left hand): double fists with release times 0.10-0.80 s, a slow
   double fist, a single fist, a moving (swiping) fist, and the double fist with 10 % of the
   frames carrying the other hand's label (the measured worst case).
2. Arbitration: what the production engine emits on the same frames (Open Palm pause, fist
   swipes): a double fist must not pause playback or scroll.
3. Real development recordings (no double fists performed; many fists and fist swipes): every
   event is a false double fist.

Synthetic results concern the logic only; sensitivity on real double fists needs 016B data.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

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
from interactive_scrolling.research.hand_state import DoubleFistRecognizer  # noqa: E402
from interactive_scrolling.research.lab import ProductionCandidate, run_frames  # noqa: E402
from interactive_scrolling.research.synthetic_hand import (  # noqa: E402
    FIST,
    OPEN,
    H,
    W,
    make_observation,
)
from interactive_scrolling.vision.landmarks import Handedness  # noqa: E402

FPS = 30.0
NS = 1_000_000_000


def clip(
    hand: Handedness,
    release_s: float,
    fist_s: float = 0.25,
    move_px_s: float = 0.0,
    flip_share: float = 0.0,
    fists: int = 2,
    seed: int = 3,
):  # type: ignore[no-untyped-def]
    """Open 1.0 s, then ``fists`` fists of ``fist_s`` separated by open releases, then open 1.0 s."""
    rng = np.random.default_rng(seed)
    plan = [(OPEN, 1.0)]
    for k in range(fists):
        plan.append((FIST, fist_s))
        if k < fists - 1:
            plan.append((OPEN, release_s))
    plan.append((OPEN, 1.0))
    frames, t = [], 0.0
    x0 = 700.0 if hand is Handedness.LEFT else 500.0
    for pose, dur in plan:
        for _ in range(round(dur * FPS)):
            label = hand.swapped() if rng.random() < flip_share else hand
            pos = (x0, 420.0 - move_px_s * t)
            frames.append(
                (NS + int(t * NS), (make_observation(pose, pos, 110.0, handedness=label),), W, H)
            )
            t += 1 / FPS
    return frames


def cases() -> list[tuple[str, str | None, list]]:
    out = []
    for hand in (Handedness.RIGHT, Handedness.LEFT):
        want = f"double_fist_{hand.value.lower()}"
        h = hand.value.lower()
        for release in (0.10, 0.20, 0.35, 0.50):
            out.append((f"{h}/release_{release:.2f}s", want, clip(hand, release)))
        out.append((f"{h}/release_0.80s (too slow)", None, clip(hand, 0.80)))
        out.append((f"{h}/single_fist", None, clip(hand, 0.2, fists=1)))
        out.append(
            (
                f"{h}/moving_fist (swipe)",
                None,
                clip(hand, 0.2, move_px_s=900.0, fists=1, fist_s=0.4),
            )
        )
        out.append((f"{h}/double_fist_moving", None, clip(hand, 0.2, move_px_s=600.0)))
        out.append((f"{h}/labels_10pct_flipped", want, clip(hand, 0.2, flip_share=0.10)))
    return out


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
    ap.add_argument("--v1", action="store_true", help="any non-fist release (v1)")
    args = ap.parse_args()
    from interactive_scrolling.research.hand_state import HandStateParams

    params = HandStateParams(open_release=not args.v1)
    if args.session:
        return evaluate_sessions(
            args.session,
            lambda: DoubleFistRecognizer(params),
            {"double_fist_right": "double_fist_right", "double_fist_left": "double_fist_left"},
            "DOUBLE FIST on sessions",
            args.json,
        )
    result: dict = {
        "environment": environment(),
        "dataset": [{"file": n, "sha256": sha256(REC / n)} for n in SETS["dev-all"]],
        "version": "v1" if args.v1 else "v2",
        "synthetic": [],
        "real_specificity": {},
    }
    ok = 0
    all_cases = cases()
    print(f"{'case':34s} {'want':20s} {'candidate':34s} production")
    for name, want, frames in all_cases:
        got = [e.gesture for e in run_frames(DoubleFistRecognizer(params), frames)]
        prod = [e.gesture for e in run_frames(ProductionCandidate(), frames)]
        passed = got == ([want] if want else [])
        ok += passed
        result["synthetic"].append(
            {"case": name, "want": want, "candidate": got, "production": prod, "pass": passed}
        )
        print(f"{name:34s} {want or '-':20s} {','.join(got) or '-':34s} {','.join(prod) or '-'}")
    print(f"\nSYNTHETIC: {ok}/{len(all_cases)} cases as intended")
    prod_any = sorted({g for r in result["synthetic"] for g in r["production"]})
    print(f"ARBITRATION: production events on double-fist clips: {prod_any or 'none'}")
    result["arbitration_production_events"] = prod_any
    false, seconds, withheld = [], 0.0, 0
    for name in SETS["dev-all"]:
        path = REC / name
        guard(path)
        frames = load(path)
        seconds += (frames[-1]["t_ns"] - frames[0]["t_ns"]) / 1e9
        rec = DoubleFistRecognizer(params)
        for f in frames:
            for e in rec.update(tracking_of(f, False)):
                false.append({"recording": name, "label": f["label"], "event": e.gesture})
        withheld += rec.withheld
    result["real_specificity"] = {
        "seconds": round(seconds, 1),
        "false_double_fists": len(false),
        "withheld_unclear_hand": withheld,
        "where": false,
    }
    print(
        f"REAL development recordings ({seconds / 60:.1f} min, no double fists performed): {len(false)} false double fists; {withheld} withheld (unclear hand)"
    )
    for item in false[:15]:
        print(f"     {item['recording'][9:30]:22s} {item['label']:26s} {item['event']}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(f"written {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
