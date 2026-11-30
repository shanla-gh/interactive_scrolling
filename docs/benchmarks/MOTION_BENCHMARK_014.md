# Motion benchmark — Brief 014 (0.14.0b1)

**The shipped recognition is unchanged from 0.13.0b1.** No Brief 014 candidate improved the
new real recordings enough to adopt (`MOTION_EXPERIMENTS_014.md`); every new option is off by
default. This document is the baseline measurement on the new data, plus the regression checks.

## Historical definitions, verified (CP 2.1)

* The Brief 013 "**11 accidental events in 249 s**" were **engine recognitions** in the
  negative segments of the four historical recordings (replayed, scripted). They were not
  dispatched or executed browser actions. In Live mode each would have been dispatched.
  A pose segment may contain one event of its own pose.
* "**Recall 79–93 % / precision 72–85 %**": per direction over all detectors on the historical
  development recordings, with the prompt count as the denominator.
* "**Decision latency p95 607 ms**": stroke qualified → confirmed, on the 12 gestures of the
  full-app replay recording (`benchmark_modes.py`). In Brief 014 the same definition on the new
  recordings gives p95 0.528 s (development) and 0.59 s (independent). It is not the time from
  movement start, which adds the stroke duration (median 0.16–0.18 s).

## New development data (2 sessions, 106 prompted directional gestures, 150 s negative)

| Profile | Correct | Up / Down / Left / Right | Wrong | Dup (prompt / true) | Recognitions in negatives | Decision p95 |
|---|---|---|---|---|---|---|
| default | 71 (67 %) | 30/50, 30/40, 4/8, 7/8 | 22 | 9 / 0 | 8 (3.2 per minute) | 0.528 s |
| personal | 71 | 26/50, 34/40, 4/8, 7/8 | 23 | 11 / 0 | 9 (3.6 per minute) | 0.529 s |
| finger only | 67 | 29/50, 27/40, 4/8, 7/8 | 22 | 9 / – | 3 (1.2 per minute) | 0.528 s |
| hybrid | 73 | 31/50, 31/40, 4/8, 7/8 | 22 | 9 / – | 3 (1.2 per minute) | 0.528 s |

Synthetic degradations of the same data (default): 20 fps 58 correct / 30 wrong; 15 fps 65 /
23; 10 % frame loss 70 / 17. Lower frame rates increase wrong-direction events, as in the
historical data.

## Independent evaluation (H013-01)

See `MOTION_INDEPENDENT_EVALUATION_014.md`: 34/53 correct, 6 wrong, 0 true duplicates, 0
recognitions in 75 s of negatives, decision p95 0.59 s.

## Regression

* Gate against the frozen 0.6.0b1 baselines on the four historical recordings: **no regression
  in all five configurations** (11 → 11 negative events, confirmation median unchanged). The
  gate's recording list is now explicit; its glob had added the new sessions and reported a
  false regression.
* Unit and integration tests for the engine, calibration and the new movement history pass.

## Scenarios without suitable real data

Two-hand scenarios beyond incidental frames (108 / 362 two-hand frames, no labelled task);
different camera distances and lighting (one setting); 30 minutes of negative activity (only
150 s development + 75 s independent); deliberate reversals (4 per session); a second person.
