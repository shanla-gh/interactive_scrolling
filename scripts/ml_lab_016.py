# ruff: noqa: E501 - report lines
"""Brief 016A (M157): can a small temporal model tell a stroke from its return at decision time?

Builds causal movement examples (``research.features``) from the development landmark recordings,
then compares rules and small models with leave-one-recording-out validation. Optionally adds
time-scaled copies of the *training* recordings (augmentation never touches the held-out fold).

    python scripts/ml_lab_016.py --set dev-all --json reports/b16a/ml_dev.json

Labels are weak (prompted direction; Brief 014 method) and come from one person: results are
feasibility evidence for Brief 016B, not accuracy claims.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from cve_lab import REC, SETS, environment, guard, sha256  # noqa: E402
from evaluate_gestures import expectation_for, load  # noqa: E402
from interactive_scrolling.research.features import (  # noqa: E402
    FEATURES,
    recording_examples,
    session_examples,
)
from interactive_scrolling.research.models import (  # noqa: E402
    Boosted,
    Forest,
    Logistic,
    Majority,
    RuleOrder,
    RuleSpeed,
    arrays,
    grouped_cv,
)
from interactive_scrolling.research.sessions import load_session  # noqa: E402

MODELS = {
    "majority": Majority,
    "rule_order": RuleOrder,
    "rule_speed": RuleSpeed,
    "logistic": Logistic,
    "forest": Forest,
    "boosted": Boosted,
}


def time_scaled(frames: list[dict], factor: float) -> list[dict]:
    t0 = frames[0]["t_ns"]
    return [{**f, "t_ns": t0 + int((f["t_ns"] - t0) * factor)} for f in frames]


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--set", default="dev-all", choices=sorted(SETS))
    ap.add_argument(
        "--augment",
        default="",
        help="comma-separated time-scale factors for training copies, e.g. 0.8,1.25",
    )
    ap.add_argument(
        "--session",
        type=Path,
        action="append",
        default=[],
        help="a Brief 016 research session folder (repeatable); replaces --set. Holdout "
        "sessions are refused.",
    )
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    if args.session:
        paths = [d / "frames.jsonl" for d in args.session]
        names = [d.name for d in args.session]
        if len(set(names)) != len(names):
            print("two sessions share a recording id; each must be its own validation group")
            return 2
        frames_by = {d.name: load_session(d)[1] for d in args.session}  # refuses holdouts

        def examples_of(frames: list[dict], name: str) -> list:
            return session_examples(frames, name)
    else:
        paths = [REC / p for p in SETS[args.set]]
        for p in paths:
            guard(p)
        frames_by = {p.stem: load(p) for p in paths}

        def examples_of(frames: list[dict], name: str) -> list:
            return recording_examples(frames, name, expectation_for)

    examples = []
    for name, frames in frames_by.items():
        examples.extend(examples_of(frames, name))
    x, y, g = arrays(examples)
    if len(set(g)) < 2:
        print("leave-one-recording-out needs examples from at least two recordings")
        return 2
    print(
        f"{len(examples)} decision-point examples ({int(y.sum())} strokes, {int((1 - y).sum())} returns) from {len(paths)} recordings"
    )
    for grp in sorted(set(g)):
        m = g == grp
        print(f"   {grp:42s} {int(m.sum()):4d} examples, stroke share {y[m].mean():.2f}")
    factors = [float(f) for f in args.augment.split(",") if f.strip()]
    augmented = {}
    for f in factors:
        for name, frames in frames_by.items():
            augmented.setdefault(name, []).extend(examples_of(time_scaled(frames, f), name))
    result: dict = {
        "environment": environment(),
        "dataset": [
            {"file": f"{p.parent.name}/{p.name}" if args.session else p.name, "sha256": sha256(p)}
            for p in paths
        ],
        "features": list(FEATURES),
        "examples": len(examples),
        "strokes": int(y.sum()),
        "validation": "leave one recording out; standardisation inside the fold",
        "augment_time_scales": factors,
        "models": {},
    }
    print(
        f"\n{'model':26s} {'accuracy':>9s} {'balanced':>9s} {'stroke rec':>11s} {'return rec':>11s} {'us/decision':>12s}"
    )
    for key, factory in MODELS.items():
        if factors and key in ("logistic", "forest", "boosted"):
            # Augmented training: the held-out recording's copies are excluded inside the fold.
            res = cv_with_augmentation(examples, augmented, factory)
        else:
            res = grouped_cv(examples, factory)
        model = factory().fit(x, y)
        t0 = time.perf_counter()
        for _ in range(200):
            model.proba(x[:1])
        us = (time.perf_counter() - t0) / 200 * 1e6
        res["inference_us"] = round(us, 1)
        if isinstance(model, Logistic):
            res["weights_all_data"] = model.weights()
        result["models"][key] = res
        print(
            f"{model.name:26s} {res['accuracy']:9.3f} {res['balanced_accuracy']:9.3f} {res['stroke_recall']:11.3f} {res['return_recall']:11.3f} {us:12.1f}"
        )
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(result, indent=1, default=str), encoding="utf-8")
        print(f"\nwritten {args.json}")
    return 0


def cv_with_augmentation(examples, augmented, factory) -> dict:  # type: ignore[no-untyped-def]
    x, y, g = arrays(examples)
    pred_all = np.zeros(len(y))
    for group in sorted(set(g)):
        test = g == group
        train = [e for e in examples if e.group != group]
        for name, extra in augmented.items():
            if name != group:
                train.extend(extra)
        xt, yt, _ = arrays(train)
        model = factory().fit(xt, yt)
        pred_all[test] = (model.proba(x[test]) >= 0.5).astype(float)
    sr = float((pred_all[y == 1] == 1).mean())
    rr = float((pred_all[y == 0] == 0).mean())
    return {
        "accuracy": round(float((pred_all == y).mean()), 3),
        "balanced_accuracy": round((sr + rr) / 2, 3),
        "stroke_recall": round(sr, 3),
        "return_recall": round(rr, 3),
        "augmented": True,
    }


if __name__ == "__main__":
    raise SystemExit(main())
