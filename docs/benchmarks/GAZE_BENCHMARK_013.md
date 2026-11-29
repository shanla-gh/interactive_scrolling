# Gaze benchmark — Brief 013 (Gaze Engine 3.0 investigation)

## Data

* **New recording:** `gaze_20261129_183220_20db8e` (the Director, normal light, protocol 2:
  13-dot calibration, sweep, 8 evaluation fixations, corners, a Short viewport, live segments).
  It lasts 99.9 s with 2,999 observations at 32.3 per second, from a 1536 × 864 logical
  screen (device-pixel ratio 1.25, 344 × 194 mm). It is the first recording made with the app's
  own camera format (1280 × 720) and the Brief 012 eye details. It is **not committed**
  (private, face-derived data).
* **Independence:** no estimator, input set or constant was tuned on this recording before the
  numbers in table 1 were produced. **One change was then made on it:** the eye-disagreement
  gate, from 0.18 to 0.25 (table 3). Results with 0.25 are therefore development results.
* The Brief 012 held-out recording is not used as evidence (the Brief says it is no longer
  fresh).
* **Small sample:** 8 fixation targets and 12 Short positions, from one person and one
  session. Region accuracies such as 7/8 carry wide uncertainty (with 8 targets, one target
  changes the result by 12.5 points).

## 1. Estimators on the new recording (gate 0.18, as shipped in 0.12)

Fixation = the median over each evaluation dot. Per sample = every observation of the 8 dots
(n = 246). Coverage = the share of observations with an estimate.

| Estimator | Fixation median | x / y median abs | x / y bias | Vertical thirds | 3 × 3 regions | Per-sample median (p90) | Coverage |
|---|---|---|---|---|---|---|---|
| Brief 011 physical ray | 426.3 px | 248.7 / 346.8 | +248.7 / −87.6 | 0/8 | 0/8 | 433.6 (639.8) | 1.0 |
| **Engine 2.0 (shipped)** | **112.3 px** | 72.6 / 56.6 | −62.3 / −56.6 | **7/8** | **6/8** | 120.0 (238.9) | 1.0 |
| Engine 2.0 with 1280-px face input | 118.8 px | 43.1 / 45.9 | −10.4 / −23.5 | 8/8 | 7/8 | 108.6 (254.6) | 1.0 |

Inside the Short (12 positions in a 9:16 viewport):

| Estimator | Median error (share of the Short) | Thirds of the video | 3 × 3 of the video |
|---|---|---|---|
| Brief 011 physical ray | 0.388 | 4/12 | 0/12 |
| **Engine 2.0** | **0.084** | **9/12** | **9/12** |
| Engine 2.0, 1280-px input | 0.129 | 9/12 | 9/12 |

Live segments (Engine 2.0): the gaze point is shown during 94 % of the transitions (error
179 px), 62 % of the head-moves-eyes-fixed segment (217 px), 39 % of blinks (117 px), 52 % at
a far distance (175 px), and **26 % of the look-away segment**. A point shown while the user
looks away is a false display.

The 1280-px face input lowers the horizontal error (43 vs 73 px) but not the median, and it
costs a second, larger face-landmark inference. It is not selected. It is available as an
option for further data.

## 2. Which inputs carry the vertical signal (research tool, same recording)

`scripts/gaze_research_012.py`, one estimator per input set (`reports/b13/research_protocol2.*`).
y-axis inputs: `cv` corner-relative iris, `ap` lid aperture, `op` openness, `ov` lid offset,
`lv` look-direction scores.

| Candidate | Fixation | x | y | Vertical thirds | 3 × 3 |
|---|---|---|---|---|---|
| B1 per-axis, y lid offset (Brief 012 inputs) | 253 | 73 | 238 | 0/8 | 0/8 |
| B3 y openness + lid offset | 252 | 73 | 236 | 0/8 | 0/8 |
| B4 + head terms | 253 | 28 | 230 | 0/8 | 0/8 |
| B9 y corner-relative iris only | 116 | 73 | 92 | 3/8 | 2/8 |
| B10 y look-direction scores only | 248 | 73 | 234 | 0/8 | 0/8 |
| **B6 y corner-relative iris + lid aperture** | **95** | 73 | 64 | 4/8 | 3/8 |
| B7 y eye details + openness + lid offset | 112 | 73 | 57 | 7/8 | 6/8 |
| B8 + look-direction scores | 120 | 45 | 54 | 7/8 | 6/8 |
| B5 per-user input choice (Engine 2.0) | 112 | 73 | 57 | 7/8 | 6/8 |

**Finding:** the vertical signal on this recording comes from the Brief 012 *eye details*, the
iris position relative to the eye corners plus the lid aperture. Without them, vertical
accuracy is 0/8. Engine 2.0's per-user input choice picked B7. B6 has the lowest median but
puts fewer dots in the right region (4/8 vs 7/8). On 8 targets that difference is not decisive,
so B5 (per-user choice) stays.

## 3. The eye-disagreement gate

Observations were rejected when the two eyes' iris offsets differed by more than 0.18 eye
widths. On this recording the offsets differ by **0.149 at the median (p95 0.175)** while the
person looks at a dot. This is a constant per-person offset that the per-eye model absorbs. The
gate rejected 357 of 2,999 observations, including **136 of 637 inside the Short (21 %)**.

| Gate | Observations re-accepted | Fixation | Vertical thirds | 3 × 3 | Short thirds | Corners |
|---|---|---|---|---|---|---|
| 0.18 (0.12.0b1) | — | 112.3 px | 7/8 | 6/8 | 9/12 | 154.8 px |
| **0.25 (0.13.0b1)** | 599 (across both feature sets) | 113.2 px | 7/8 | 5/8 | 10/13 | 142.7 px |
| 0.30 | 599 | 113.2 px | 7/8 | 5/8 | 10/13 | 142.7 px |

The error is unchanged, coverage inside the Short goes up, and one fixation moves to the
neighbouring 3 × 3 region (6/8 to 5/8). Development result, chosen on this recording.

## 4. Conclusion

* Gaze Engine 2.0 on fresh data from the Director: about **112 px median (roughly 7 % of the
  screen width), vertical thirds 7/8, Short thirds 9/12**. The Brief 011 estimator gives
  426 px and 0/8 on the same data.
* There is no evidence yet from another person, other lighting, another session or another
  computer.
* The point is shown in 26 % of look-away time.
* **Recommendation: keep gaze hidden in public builds** (`build.ps1 -PublicBuild`, see
  `GAZE_NORMAL_MODE_ANALYSIS_013.md` for the flag) and continue as research. Next data needed: a
  second protocol-2 session (held out), a second person, and dim light.
