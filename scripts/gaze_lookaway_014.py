"""Brief 014 (CP 109.4): look-away visibility against on-screen visibility, per gate setting.

Replays the live gaze engine on a protocol-2 recording with different calibrated-range margins
(the engine hides an observation whose inputs lie outside the calibrated range widened by the
margin) and reports, per setting: the share of observations shown while the person looks
away (false visibility) and while looking at the screen (transitions, head movement, far
distance: incorrect hiding when low), plus the evaluation error and coverage. Development
data only (the one protocol-2 recording; no new gaze recording exists in Brief 014).

Usage: python scripts/gaze_lookaway_014.py recordings/gaze/<protocol-2>.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gaze_research_012 as research
from interactive_scrolling.gaze.axis_model import AxisModel


def main() -> int:
    path = Path(sys.argv[1])
    rec = research.load(path)
    out = {}
    for margin in (0.5, 0.35, 0.25, 0.15, 0.0):
        est = research.Wrapped(
            f"margin {margin}",
            lambda r, m=margin: AxisModel(sweep_group=research.SWEEP, range_margin=m),
        )
        res = research.evaluate_estimator(est, rec)
        replay = research.engine_replay(est.m, rec)
        live = {k: v.get("shown_share") for k, v in replay.items() if isinstance(v, dict)}
        out[margin] = {
            "fixation_px": res["evaluation"]["fixation"].get("median_px"),
            "coverage": res["evaluation"]["per_sample"].get("coverage"),
            "live_shown": live,
        }
        print(margin, json.dumps(out[margin]))
    Path("reports/b14").mkdir(parents=True, exist_ok=True)
    Path("reports/b14/gaze_lookaway.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
