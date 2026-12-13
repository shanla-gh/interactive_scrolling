# ruff: noqa: E501 - report lines
"""Brief 016A (M158): failure timeline of one prompted segment - what each candidate did, when.

    python scripts/lab_timeline_016.py --recording gestures_s13_right_20261130_073634.json --label b13_rhythm_up_x6

Top: the control fingertip's travel towards the prompted direction (palm lengths), with the weak
movement labels (``research.strokes``: stroke = towards the prompt, return = back). Bottom: one
lane per candidate, every directional event placed at its decision time and classified by the
lab's own matching rules (``research.lab.match_movements``): correct, misread return (the phase
lock), duplicate, false. Development recordings only (holdout recordings are refused).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from benchmark_motion import SHORT  # noqa: E402
from cve_lab import CANDIDATES, REC, guard, run_recording  # noqa: E402
from evaluate_gestures import expectation_for, load  # noqa: E402
from interactive_scrolling.research.lab import match_movements  # noqa: E402
from interactive_scrolling.research.strokes import (  # noqa: E402
    DIRECTION_AXIS,
    control_track,
    label_segment,
)

# Light surface, neutral inks, reserved status colours for outcomes (each with its own marker
# shape and a legend label: never colour alone).
SURFACE, INK, MUTED, GRID, AXIS = "#ffffff", "#0b0b0b", "#5c5c5c", "#e7e7e7", "#c2c2c2"
SPAN = "#d6d6d6"
OUTCOMES = {
    "correct": ("#0aac23", "o", "correct"),
    "misread_return": ("#dc3c3d", "X", "misread return (phase lock)"),
    "duplicate": ("#fbb315", "D", "duplicate"),
    "false": ("#f18a59", "s", "false command"),
}
ARROWS = {"up": "↑", "down": "↓", "left": "←", "right": "→"}


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--recording", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument(
        "--occurrence", type=int, default=0, help="which segment with this label (0 = first)"
    )
    ap.add_argument("--candidates", default="production,phase_lifecycle")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    path = REC / args.recording
    guard(path)
    frames = load(path)
    keys = sorted({f["segment"] for f in frames if f["label"] == args.label})
    if len(keys) <= args.occurrence:
        raise SystemExit(f"no segment {args.label!r} (occurrence {args.occurrence}) in {path.name}")
    key = (keys[args.occurrence], args.label)
    e = expectation_for(args.label, False, any_pose=True)
    if e is None or e.gesture is None or e.gesture not in SHORT:
        raise SystemExit(f"{args.label!r} is not a single-direction prompt")
    direction = SHORT[e.gesture]
    seg = [f for f in frames if (f["segment"], f["label"]) == key]
    t0 = seg[0]["t_ns"]
    moves = label_segment(seg, direction)
    axis, sign = DIRECTION_AXIS[direction]
    track = control_track(seg)
    palm = sorted(p for *_, p in track)[len(track) // 2]
    base = track[0][1 + axis]
    xs = [(t - t0) / 1e9 for t, *_ in track]
    ys = [sign * (pt[1 + axis] - base) / palm for pt in track]

    names = [n.strip() for n in args.candidates.split(",") if n.strip()]
    lanes = []
    for n in names:
        events, _, _ = run_recording(CANDIDATES[n](), frames, False)
        details: list = []
        score = match_movements(moves, list(events[key]), details)
        lanes.append((n, details, score))

    plt.rcParams.update(
        {
            "font.size": 10,
            "text.color": INK,
            "axes.labelcolor": MUTED,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
        }
    )
    fig, (top, bottom) = plt.subplots(
        2,
        1,
        figsize=(11, 5.6),
        sharex=True,
        gridspec_kw={"height_ratios": [3, 1.2], "hspace": 0.08},
        facecolor=SURFACE,
    )
    for ax in (top, bottom):
        ax.set_facecolor(SURFACE)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(AXIS)
        for tm in moves:
            a, b = (tm.t0_ns - t0) / 1e9, (tm.t1_ns - t0) / 1e9
            if tm.move.kind == "stroke":
                ax.axvspan(a, b, color=SPAN, alpha=0.7, lw=0)
            else:
                ax.axvspan(a, b, facecolor="none", edgecolor=SPAN, hatch="///", lw=0)
    top.plot(xs, ys, color="#474747", lw=2, solid_capstyle="round")
    top.grid(axis="y", color=GRID, lw=0.8)
    top.set_ylabel(f"fingertip travel {ARROWS[direction]}\n(palm lengths)")
    top.set_title(
        f"{path.stem} - {args.label} (prompted {direction}); movement labels are weak (prompted segments)",
        loc="left",
        fontsize=10.5,
        color=INK,
    )
    for row, (_n, details, _score) in enumerate(lanes):
        y = len(lanes) - 1 - row
        for ev, _owner, outcome in details:
            color, marker, _ = OUTCOMES[outcome]
            x = (ev.t_ns - t0) / 1e9
            bottom.scatter(
                [x],
                [y],
                s=90,
                marker=marker,
                color=color,
                edgecolors=SURFACE,
                linewidths=2,
                zorder=3,
            )
            bottom.annotate(
                ARROWS.get(ev.gesture, "?"),
                (x, y),
                xytext=(0, 9),
                textcoords="offset points",
                ha="center",
                fontsize=10,
                color=INK,
            )
    bottom.set_yticks(range(len(lanes)))
    bottom.set_yticklabels(
        [
            f"{n}\n{s.correct}/{s.intended} correct, {s.return_misread} misread"
            for n, _, s in reversed(lanes)
        ],
        fontsize=9,
    )
    bottom.set_ylim(-0.7, len(lanes) - 0.3)
    bottom.set_xlabel("time in the segment (s)")
    legend = [
        Patch(facecolor=SPAN, label="stroke (towards the prompt)"),
        Patch(facecolor="none", edgecolor=SPAN, hatch="///", label="return"),
        *[
            Line2D(
                [],
                [],
                marker=m,
                color=c,
                linestyle="",
                markersize=9,
                markeredgecolor=SURFACE,
                label=lab,
            )
            for c, m, lab in OUTCOMES.values()
        ],
    ]
    top.legend(
        handles=legend, loc="upper left", bbox_to_anchor=(1.01, 1.0), frameon=False, fontsize=9
    )
    out = (
        args.out
        or ROOT
        / "screenshots"
        / "brief016a"
        / f"timeline_{path.stem}_{args.label}_{args.occurrence}.png"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=110, bbox_inches="tight", facecolor=SURFACE)
    print(f"written {out}")
    for n, details, s in lanes:
        print(
            f"  {n:20s} "
            + " ".join(f"{ev.gesture[0].upper()}:{outcome}" for ev, _, outcome in details)
            + f"   ({s.correct}/{s.intended} correct, {s.return_misread} misread)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
