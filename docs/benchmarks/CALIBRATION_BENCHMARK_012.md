# Calibration benchmark 012: Calibration 2.0

Brief 012, Milestone 80. Data: the Director's three recordings (see GAZE_BENCHMARK_012.md).
Tool: `scripts/gaze_research_012.py` (`calibration_strategies`, `cross_session`). Charts:
`screenshots/brief012/10_calibration_comparison.png`.

## Audit of the Brief 011 workflow (CP 80.1)

| Finding | Evidence |
|---|---|
| The first dot was often not looked at: the instruction line ran across the top of the screen while the first dot was at the top left | In 2 of 3 sessions the first dot's samples matched the screen centre (fit residual 744 px when that dot was left out) |
| One dot carries a lot of weight with 9 dots | Leaving out the bad first dot moved the horizontal evaluation error from 56 to 105 px |
| Posture changed during calibration | Distance session: face scale 0.078–0.124 and pitch −12° to +19° across the dots |
| Sampling timing is fine | 1.6 s per dot, the first 0.6 s skipped: within-dot iris spread 0.002–0.02 eye widths |
| Head sweep: too short to teach head compensation | Learned head terms made evaluation worse (GAZE_BENCHMARK_012) |
| Refusal | Never triggered on these recordings (≥ 30 clean samples per dot) |
| Overfitting | Leave-one-dot-out error 92–353 px vs the evaluation error 163–261 px; it is an estimate, not an accuracy |

## Strategies (CP 80.2)

**Method.** The recorded dots stand in for other calibration layouts: fit on a subset, score on the 8 dots that no layout uses (the near-corner evaluation dots and the 4 corners).

This is a **proxy**: the extra dots were recorded after the calibration pass, at a slightly different posture.

| Layout | normal | head movement | distance (untouched) |
|---|---|---|---|
| 5 dots | 232 px | 245 | 390 |
| 9 dots (Brief 011) | 293 | **206** | 387 |
| 13 dots: 9 + inner diagonals | 242 | 227 | 488 |
| **13 dots: 9 + edge midpoints (Calibration 2.0)** | 270 | 256 | **294** |
| 17 dots | **211** | 241 | 297 |

**Result: inconclusive.**
- 13 dots with edge midpoints beat 9 dots in 2 of 3 sessions (normal, distance) and lost in one (head movement).
- No layout won in every session.

**Calibration 2.0 is therefore chosen for the mechanisms found in the audit, not for the proxy:**
- a 2 s lead-in with the instruction alone before the first dot;
- only a small counter in a screen corner during the dots;
- 13 dots in a **shuffled order**: five vertical levels for the weak vertical axis, more redundancy against one bad dot, and posture drift no longer lines up with screen position;
- the head sweep is kept.

The time grows from about 18 s to about 26 s.

**Rejected:**
- **Rejecting a dot automatically when its leave-one-out residual is large:** it rarely triggered, and when it did (the first dot) the result got worse (56 → 105 px horizontal), because the dot also anchors the fit.
- **Adaptive dot selection and repeated visits:** not evaluated; the recordings cannot simulate them. Repeated visits are the next candidate if the protocol-2 recordings still show bad single dots.

## Feedback (CP 80.3)

`calibration.assess` reports a main result plus measured problems. There is no numeric confidence.

| Result or problem | When (measured) |
|---|---|
| Good calibration | Leave-one-dot-out error ≤ 6 % of the screen diagonal and no problem |
| Limited calibration: broad regions only | ≤ 12 % |
| Recalibration recommended | > 12 % |
| Insufficient usable samples | Clean samples at fewer than 10 of 13 dots |
| Excessive head movement | Between dots: face scale changes > 15 %, face position > 6 % of the image, or yaw / pitch > 12° |
| Lighting problem | > 30 % of frames unusable, or median within-dot iris spread > 0.02 eye widths |
| Camera placement problem | Median yaw or pitch beyond 22°, or a face scale below 0.055 (far away) |

**Applied to the Director's recordings, the head-movement check would have flagged:**
- the normal session: face scale 0.089–0.126 across the dots;
- the distance session.

## Accuracy check (CP 80.4)

- **Points:** 8 screen points that are not calibration dots, plus a 3 × 3 grid in the Short.
- **Reported:**
  - typical error;
  - left-right and up-down error;
  - direction of the shift ("too low / too far left");
  - right third and right ninth (also inside the Short);
  - tracking availability, jitter (the spread of single estimates per point), and the change of shift since the previous check (drift).
- **The accuracy map** shows, per point, the target ring, the mean estimate and its spread, with the screen thirds and the Short outlined (screenshot 12). The per-point results are kept in memory only.

## Persistence (CP 80.5)

- The calibration is per screen (name, geometry, scaling) and camera (index, resolution), as in Brief 011.
- The calibration also stores the typical face scale and position. They are used to recognize a changed viewing position.
- It never adapts from unlabelled viewing.

**Cross-session use (calibrated on one session, evaluated on another):**

| Direction | Engine 2.0 | Brief 011 |
|---|---|---|
| normal → head movement | 272 px | 243 px |
| head movement → normal | 156 px | 186 px |

A calibration does not carry over reliably; recalibrating per sitting is the advice.

## Recording tools (CP 80.6)

Protocol 2 in `scripts/record_gaze.py`:
- **Setup:** the app's camera format (1280 × 720) and a lead-in.
- **Calibration:** 13 shuffled dots plus the sweep.
- **Evaluation passes:**
  - 8 evaluation dots;
  - 13 points inside a 9:16 Short (a 3 × 3 grid plus 4 random points);
  - corners;
  - left-right and top-bottom transitions;
  - head moving, blinks, look away / return, far / near.
- **Recorded data:**
  - the Brief 012 eye details;
  - the mean image brightness (one number);
  - with `--compare-input` (on by default), the same frames measured at a 1280-pixel face-model input.

Commands: `docs/milestones/BRIEF_012_VALIDATION.md`.
