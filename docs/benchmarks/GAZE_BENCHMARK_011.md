# Gaze benchmark 011 (synthetic)

**Synthetic data only. These numbers compare estimators and check the mathematics; they are
not the accuracy for a person.** No human gaze data exists in this project yet. The design
choices below (estimator, quality-gate thresholds, filter thresholds) were made on this same
simulator, so the figures are development figures, not an independent evaluation.

Scripts: `scripts/gaze_simulator.py`, `scripts/benchmark_gaze.py --head-sweep`,
`scripts/benchmark_gaze_filters.py`. Reports (local, not committed):
`reports/b11_gaze_benchmark_final.{json,txt}`, `reports/b11_gaze_filters.json`.

## Simulator

A canonical face mesh in centimetres; a pinhole camera (1280 x 720, 70 degree field of view)
1 cm above a 34.5 x 19.4 cm screen (1920 x 1080); eyeballs with radius, depth and kappa (the
angle between optical and visual axis); eyelids that partly follow vertical gaze; Gaussian
noise on landmarks (0.6 px eye corners and lids, 0.8 px iris at 640 px width) and head angles
(1.5 degrees). The real `gaze/features.extract` runs on the simulated landmarks. Five subjects
differ in kappa (0-6.5 degrees), eyeball radius (1.05-1.25 cm), eye depth and lid behaviour.

Protocol per subject: calibration on the 9 calibration dots (1.6 s each, 15 observations per
second, first 0.6 s skipped, slight head sway) plus a 3 s head sweep; evaluation on the 12
*other* evaluation points and on a 3 x 3 grid inside a centred 9:16 Short (1,066 px high),
shifted away from calibration dots. Metrics: per observation, per fixation (mean of a dot's
observations) and on the Short grid (error as a share of the Short's size, 3 x 3 region
accuracy inside the Short).

## Candidates

| Id | Estimator |
|---|---|
| P | **physical ray** (selected): head angle + calibrated gain x eyeball rotation, ray intersected with the screen plane, per-axis offset and gain fitted |
| A | geometric: direction from head angle + iris angle, no fitted gain |
| B | affine regression on binocular iris offsets (ridge, cross-validated) |
| B+ | affine + head pose and face position terms |
| C | quadratic + position terms |
| bino | separate affine per eye, averaged |
| D | 3 x 3 region classifier (nearest calibration centroid) |
| auto | the regression family chosen by leave-one-dot-out cross-validation |
| 5-pt | B+ fitted on 5 dots only (shorter calibration) |

## Results: fixation-level error (median px, 5 subjects x 12 points)

| Condition | P | A | B | B+ | C | bino | D | 5-pt |
|---|---|---|---|---|---|---|---|---|
| still | **116** | 173 | 171 | 170 | 171 | 214 | 119 | 138 |
| moved (5 cm side, 3 cm down) | **119** | 320 | 322 | 220 | 215 | 228 | 385 | 667 |
| turned 12 degrees | **157** | 164 | 183 | 270 | 264 | 243 | 276 | 524 |
| far (70 cm) | **138** | 187 | 243 | 316 | 311 | 289 | 350 | 585 |
| camera 18 cm to the side | 196 | 479 | 238 | 220 | 227 | 298 | **174** | 186 |
| half-closed eyes (55 %) | 248 | **200** | 208 | 205 | 211 | 215 | 285 | 280 |
| low light (3 x noise) | calibration refused for 5 of 5 subjects (quality gate) |

Per-observation errors are 2-3 times larger (still: P 270 px median, B 247 px): single
webcam observations are noise-dominated, which is why the fixation filter matters
(below). With zero noise the physical model reaches 36 px per observation and 11 px per
fixation, so the method itself is not the limit; landmark noise is.

## Results: inside the Short (3 x 3 grid in the Short)

| Condition | P region accuracy | P error (share of the Short) | B region accuracy | B error |
|---|---|---|---|---|
| still | **0.78** | 0.15 | 0.44 | 0.19 |
| moved | **0.56** | 0.13 | 0.22 | 0.43 |
| turned | **0.78** | 0.15 | 0.44 | 0.19 |
| far | **0.56** | 0.14 | 0.44 | 0.23 |
| camera to the side | **0.56** | 0.19 | 0.33 | 0.24 |
| half-closed | 0.56 | 0.22 | 0.56 | **0.18** |

An error of 0.13-0.15 of the Short means: top / middle / bottom and left / right halves are
distinguishable, individual objects are not. The heatmap's blur is set from this measure.

## Why the physical ray

* It is the only estimator whose error does not grow when the person moves, turns or sits
  further away (116 -> 119 / 157 / 138 px). Regressions learn "iris offset at the calibration
  head pose": moving 5 cm sideways nearly doubles B's error (171 -> 322 px).
* Head-pose terms in a regression (B+, C) help with translation but hurt with rotation and
  distance (the terms extrapolate).
* The region classifier D is as good as P when still, but collapses when the head moves.
* Weakness, accepted: half-closed eyes (248 px vs 205 px for B+); the iris offset is measured
  against an eyelid that moved. The quality gate rejects openness below 0.45.
* The 3 s head sweep during calibration helps every estimator separate head and eye
  contributions. Without it (same simulator, `benchmark_gaze.py` without `--head-sweep`):
  P 162 / 173 / 163 px (still / moved / turned) instead of 116 / 119 / 157; B+ 168 / 539 /
  420 px instead of 170 / 220 / 270.

## Temporal filter (low-noise condition, P)

| Filter | steady error | jitter | latency to a new target | reached |
|---|---|---|---|---|
| none | 155 px | 158 px | 0.0 s | 1.00 |
| EMA 0.15 s | 91 | 59 | 0.20 | 0.97 |
| EMA 0.30 s | 128 | 47 | 0.33 | 0.74 |
| median of 7 | 91 | 48 | 0.27 | 0.90 |
| One Euro | 119 | 100 | 0.07 | 1.00 |
| Kalman (constant velocity) | 327 | 33 | 0.23 | 0.18 |
| **fixation filter, jump 350 px (selected)** | **86** | **24** | 0.13 | 0.92 |
| fixation filter without the small-jump rule | 94 | 23 | 0.13 | 0.85 |

At the default noise the fixation filter (jump 350) gives 180 px steady error and 75 px
jitter with 0.2 s latency (unfiltered: 271 px, 265 px).

## Rejected approaches

| Approach | Reason |
|---|---|
| Iris offset -> screen affine (Brief 010 check) | head movement dominates the error (above) |
| Regression with head-pose terms | helps translation, hurts rotation and distance |
| Separate per-eye models | 40-60 % of observations lost to eye disagreement, not more accurate |
| Region classifier as the point | collapses with head movement |
| 5-dot calibration | 138 px still but 524-667 px after moving or turning |
| Strict eye-agreement gate (0.10) | rejected 44 % of observations without improving the estimate; 0.18 kept |
| One Euro filter | 100-200 px jitter at webcam noise |
| Constant-velocity Kalman | lags every saccade (reached the new target in 18 % of transitions) |
| Separate head-pose smoothing | no consistent gain |

## What a person must measure

The in-app accuracy check (Settings -> Eye tracking) and `scripts/record_gaze.py` +
`scripts/evaluate_gaze_recording.py` give the same metrics on real observations: per
observation and fixation error, region accuracy, Short-relative error, head movement with
fixed eyes, blinks, looking away, distance. See `docs/guides/EYE_CALIBRATION.md`.
