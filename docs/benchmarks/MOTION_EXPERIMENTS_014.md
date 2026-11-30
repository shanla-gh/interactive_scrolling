# Motion experiments ledger — Brief 014

Every experiment run in Brief 014, including all rejected ones. Tools: `scripts/motion_eval_014.py`
(scoring), `motion_strokes_014.py`, `motion_learned_014.py`, `motion_candidates_014.py`. Raw
results are in `reports/b14/` (not committed).

## Data, separation and scoring (fixed before any experiment)

* **Development data (Brief 014):** the Director's two Brief 013 sessions,
  `gestures_s13_right_20261130_073634` and `gestures_s13_left_20261130_074120`. Each is 274 s at
  30 fps (8,226 / 8,225 frames, 1280 × 720, landmarks only, no images), with 18 labelled
  segments. Prompt-based expected directional gestures: 106. Negative activity: 150 s.
* **Independent evaluation:** `holdout_H013-01_s13_right` (SHA-256 `43aef23d…`). Only its
  manifest was read before the final run (`MOTION_INDEPENDENT_EVALUATION_014.md`).
* **Historical regression set:** the four recordings of Briefs 006–013. The gate is now pinned
  to them; its glob had silently added the new sessions.
* **Prompt-based scoring** (as in earlier briefs): per label, correct = min(events, prompted).
  Duplicates = events beyond the prompt. Wrong = opposite direction. Precision per direction =
  correct ÷ every event of that direction in scored segments, negatives included. Events are
  engine **recognitions** (what Live mode dispatches), not browser actions.
* **Time-aligned scoring (new):** the ground truth is the person's actual movements. Every
  prompted-direction index-fingertip movement of ≥ 0.8 palm lengths, split by a turning-point
  filter with 0.3-palm hysteresis, is one intended stroke. Each event is matched to the
  movement under way when the stroke qualified. Outcomes: `tp`, `dup` (a second event on the
  same stroke, a true duplicate), `wrong` (an event on a return movement), `unmatched` and
  `missed`. Added because the Director often made **more repetitions than prompted**. For
  example, the flick-up segment has 9 upward movements of ≥ 0.8 palms (prompted 5), so the
  prompt-based "duplicates" are mostly real extra strokes, not engine duplicates.

## Baseline (Brief 013 engine, 0.13.0b1) on the development data

| Profile | Correct / 106 | Up / Down / Left / Right | Precision (u/d/l/r) | Wrong | Dup (prompt) | Neg / 150 s | Aligned recall | Aligned wrong | True dup |
|---|---|---|---|---|---|---|---|---|---|
| default (`motion`) | 71 | 30/50, 30/40, 4/8, 7/8 | .70 .67 .57 .47 | 22 | 9 | 8 | 58/127 (0.46) | 16 | 0 |
| personal (saved v6 settings + calibration profile) | 71 | 26/50, 34/40, 4/8, 7/8 | .68 .63 .57 .47 | 23 | 11 | 9 | 58/127 | 17 | 0 |
| finger only | 67 | 29/50, 27/40, 4/8, 7/8 | .71 .64 .80 .54 | 22 | 9 | 3 | – | – | – |
| hybrid (finger + fist) | 73 | 31/50, 31/40, 4/8, 7/8 | .72 .67 .80 .54 | 22 | 9 | 3 | – | – | – |

Half-heart: 1/8 with default settings, **7/8 with the Director's saved calibration profile**
(personal heart template). Stop pose: 6/6 in every profile.

## Experiments (default profile unless noted)

| # | Hypothesis | Change | Correct | Wrong | Neg | Aligned recall | Decision |
|---|---|---|---|---|---|---|---|
| X2 v1 | A missed first stroke causes a phase lock; compare a qualifying stroke with the previous unrecognized movement by speed (the stroke is faster in 83 % of pairs) | movement-history arbiter (`gestures/cycle.py`) | 59 | 18 | 7 | – | **Rejected**: recall loss |
| X2 v2 | v1 failed because of the partial-vs-full speed comparison and known returns | like-for-like speed; exempt known returns | 62 | 21 | 7 | – | **Rejected**: the exemption keeps the cascade alive (symmetric with the correct phase) |
| X2 v3 | as v2 without the exemption; ignore the hand arriving | ratio 1.0 / 0.8 | 63 / 64 | 18 / 20 | 7 | – | **Rejected**: label check of every veto: 5 held back a return, **8 held back a real stroke** |
| X3a | Fast motion makes the pose read "other"; accept it | finger detector accepts pointing or other | 69 | **37** | 11 | – | **Rejected**: returns and wind-ups qualify |
| X3b | as X3a, any pose | finger detector accepts any pose | 73 | **42** | 14 | – | **Rejected** |
| X1 | Whole-hand swipes with an open palm are excluded (stop-pose rule) | the whole-hand detector accepts an open palm, except within 1 s of a held stop pose | 72 (74 without the guard) | 22 | 8 | 59/127 | **Not adopted**: +1 (whole-hand up 3 → 4/8), within noise; option `hand_open_palm` |
| X5 | About 40 vertical strokes were committed to a horizontal direction at onset and rejected as diagonal | re-commit to the dominant axis | 68 | 22 | 8 | – | **Rejected**: duplicates 9 → 13 |
| X6 | The palm path could catch pointing strokes the finger path rejects for pose | the whole-hand detector also accepts a pointing onset | 74 | 22 | 8 | 61/127 | **No effect** beyond X1 |
| X7 | Strokes are lost as "too short" | distance 0.6 / 0.7 palms (with X1) | 73 / 72 | 24 / 24 | 8 / 9 | 61/127 | **Rejected**: no recall gain, more wrong |
| Z | A pose-free movement-segmentation recognizer (architectures B + C) | fingertip turning points, early firing at the distance threshold, return = the next opposite movement | 54 / 52 / 47 (three settings) | 15 / 15 / 14 | **54 / 45 / 44** | (flattered: same segmentation as the ground truth) | **Rejected**: 3–6× more false events; the pose gate does necessary work |
| X8 | The decision delay comes from the downward stop rule | `down_stop_fraction` 0.7 / 0.85; `DOWN_WAIT_MAX_S` 0.25 / 0.1 | 72 | 22 | 8 | 59/127 | **No effect** on the decision delay (p95 stays 0.528 s): not its source |
| X9 | The decision delay comes from the flick recovery wait (a curled finger at the end of a stroke waits until the finger re-extends or the tip moves back 0.25 palms) | `FLICK_RECOVERY_PALMS` 0.1; `HAND_MOTION_SHARE` 0.25 | 74 / 71 | 23 / 22 | 8 / 8 | 59 / 58 | **Not adopted**: decision p95 0.528 → 0.464 s, +3 correct, +1 wrong (development data only; the independent recording is spent) |
| F | A small learned model separates stroke from return | logistic regression, causal features, **session-level separation** (train right, test left and vice versa) | – | – | – | – | **Rejected**: 74.6 % / 75.3 % accuracy, below the plain speed rule (80.4 % / 77.5 %) |

## Analyses that shaped the experiments

* **What separates a stroke from its return** (fingertip, vertical, development data):
  amplitude is identical (median 1.15 palms both); strokes are faster (peak speed 9.3–9.5 vs
  5.5–6.5 palms/s) and shorter (0.34–0.40 vs 0.58–0.59 s), but the distributions overlap
  heavily. Pairwise, the stroke has the higher mean speed than its own return in 224 of 270
  pairs (83 %). Pausing at "home" between strokes is near chance (55 %). The pointing-pose share
  is the same (median 0.5 for both). **Conclusion:** from the observed motion alone, a single
  movement often cannot be classified as stroke or return. The engine depends on catching the
  first stroke and treating the next opposite movement as its return.
* **Why first strokes are missed** (rejection codes of the prompted direction): too short 94,
  pose 41, return 28 (real strokes suppressed after a wrong lock), cooldown 13, diagonal 6,
  not armed 5, tracking lost 5. About 40 more vertical strokes were committed to a horizontal
  direction at onset.
* **Pose under motion:** about half of real strokes have the pointing pose in under 50 % of
  their frames (median share 0.5). Relaxing the pose rule raises recall of strokes and of
  returns alike (X3).

## Not run

* **Higher camera frame rates:** the webcam delivers about 30 fps in every mode (Brief 013
  probe). The new recordings measured 30.0 fps overall, with irregular delivery (5 % of the
  intervals > 50 ms, maximum 86 ms).
* **Alternative hand-tracking models:** not evaluated; a heavier model would change the
  minimum hardware. Tracking coverage varies widely between segments. The hand is present in
  55–100 % of the frames of the failing positive segments, for example 233 of 421 frames
  (55 %) in the left-hand rhythmic-up segment and 359 of 359 in the right-hand whole-hand-up
  segment. Tracking loss is therefore a real contributor in some segments (it cannot be
  recovered by recognition), while others fail with the hand fully tracked.
* **Optical flow / image-based assistance:** the recordings contain landmarks only (no
  images), so it cannot be evaluated offline.
