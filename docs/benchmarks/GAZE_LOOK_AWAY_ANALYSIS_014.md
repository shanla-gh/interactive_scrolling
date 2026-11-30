# Gaze look-away analysis — Brief 014 (CP 109.4)

Development data only: the protocol-2 recording `gaze_20261129_183220_20db8e` (the Director,
normal light). Tool: `scripts/gaze_lookaway_014.py` (`reports/b14/gaze_lookaway.json`).

## What the engine already distinguishes

The live engine hides the point (and says why) when:
* the face is missing;
* the eyes are closed or blinking;
* the head is turned too far;
* the face is too small;
* the two eyes disagree;
* the inputs lie **outside the calibrated range** widened by `RANGE_MARGIN` (0.5 calibrated
  input widths).

Looking outside the video but still at the screen is **not** hidden: the point is shown
outside the Short.

## The trade-off (share of observations with a visible point)

| Margin | Look-away (should be low) | Transitions (on screen) | Head moves, eyes fixed | Far distance | Corners | Evaluation coverage | Fixation error |
|---|---|---|---|---|---|---|---|
| **0.5 (shipped)** | **26.2 %** | 93.5 % | 62.2 % | 52.5 % | 86.9 % | 1.0 | 112.3 px |
| 0.35 | 24.6 % | 93.5 % | 57.8 % | 47.5 % | 86.9 % | 1.0 | 112.3 px |
| 0.25 | 16.4 % | 93.5 % | 55.6 % | 47.5 % | 86.9 % | 1.0 | 112.3 px |
| 0.15 | 14.8 % | 93.5 % | 50.0 % | 45.9 % | 86.9 % | 1.0 | 112.3 px |
| 0.0 | 9.8 % | 87.0 % | 37.8 % | 39.3 % | **38.4 %** | **0.80** | 84.4 px |

* 0.25 removes about 40 % of the false visibility (26 → 16 %). The cost is fewer shown points
  during head movement (62 → 56 %) and at a far distance (52 → 48 %). Evaluation coverage and
  error are unchanged.
* 0.0 reaches 10 % false visibility only by hiding most corner gazes and a fifth of the
  evaluation: the "low false visibility by disabling valid observations" the Brief rules out.

## Decision

**Not changed.** 0.25 is the candidate for the next gaze run. It is chosen on the only
protocol-2 recording, so it must be confirmed on a held-out session before it ships. Request:
one protocol-2 recording with the look-away and head-movement passes (about 4 minutes,
`BRIEF_014_VALIDATION.md`).

Not investigated with data: separating "off the display" from "off the video" by head
orientation alone. The recording has no labelled off-display targets other than the look-away
pass.
