# Gaze benchmark 012: Gaze Engine 2.0 on the Director's real recordings

Brief 012, Milestones 78 and 79. Tool: `scripts/gaze_research_012.py`, whose output is in
`reports/b12/research_final.json` (local). The charts are in `screenshots/brief012/01-11*.png`.
The recordings stay local (`recordings/gaze/`, git-ignored). This document holds only
aggregate numbers.

## Data (CP 78.1)

| Session | Note (Director) | Length | Rate | Labelled observations | Split |
|---|---|---|---|---|---|
| `…161646_4ab118` | normal lighting, normal viewing distance | 72.7 s | 32/s | 2,064 | development |
| `…161814_196c58` | head movement, normal lighting | 73.0 s | 32/s | 2,074 | development |
| `…161937_4a475a` | different viewing distance | 73.1 s | 32/s | 2,076 | **untouched**: evaluated once, at the end |

- **Screen:** 1536 × 864 logical pixels at 125 % (1920 × 1080 physical), 34.4 × 19.4 cm.
- **Camera:** 640 × 480 in the Brief 011 recorder. The app uses 1280 × 720, so the recorder now uses that too.
- **Head movement and lighting:** only as the notes say. Distance is not measured in cm.
- **Contents:** per-eye iris offsets and blink-score openness, head angles, face position and scale. No landmarks or images.

**Ground truth.** Every pass except "look away" shows a known dot:
- 9 calibration dots plus a 3 s head sweep;
- 12 evaluation dots (none of them a calibration dot);
- 4 corners;
- transitions, head moving, blinks, return, far and near.

All 12 evaluation dots are full-screen points. None was inside a Short-shaped viewport, so **no direct video-region measurement exists**. Video-relative numbers below are errors expressed in the size of a full-height 9:16 Short (486 × 864 px).

**Separation (CP 78.3).**
- The split is by session. Adjacent frames are never split.
- Every estimator is fitted on its own session's calibration pass and scored on the other passes of that session.
- Choices (inputs, filter, thresholds) were made on the two development sessions only. The third session was run once, with the final configuration.
- Three sessions of one person are not enough for a separate validation set; this is reported as a limitation.

**Missing from the data:**
- labelled targets inside a Short;
- real low-light recordings;
- a second person.

The recorder's protocol 2 adds a Short viewport, vertical transitions and the Brief 012 eye details.

## Brief 011 baseline on real data (CP 78.2)

Fixation level: the mean estimate per dot after 0.6 s; denominator 12 dots per session; coverage 100 % (no evaluation observation was rejected).

| Session | Error (median) | p90 | Left-right | Up-down | Right third (vertical) | Right ninth | Error / Short |
|---|---|---|---|---|---|---|---|
| normal | 202 px | 340 | 48 | 191 | 2 / 12 | 2 / 12 | 0.27 |
| head movement | 246 px | 394 | 46 | 186 | 5 / 12 | 4 / 12 | 0.29 |
| distance (untouched) | 477 px | 829 | 204 | 407 | 5 / 12 | 1 / 12 | 0.69 |

**Compared with the Brief 011 simulation:**
- the simulation predicted 116–157 px;
- the right ninth was at chance (1/9);
- corners were 420–640 px off.

The Director's in-app accuracy check gave the same picture: 202 px, 33 % right ninth.

## Why the Brief 011 gaze was poor (CP 78.4)

Each mechanism was measured; the failure is not a single threshold.

1. **Vertical gaze had almost no signal (dominant).**
   - The vertical iris offset was measured against the eyelid midpoint, and the lids follow the eye up and down. Across the full screen height it changed by 0.03 eye widths, about the same as its noise. Its correlation with the target's height was −0.06.
   - The physical ray's vertical axis therefore ran on head pitch and face position alone.
   - The real vertical signal is in the lids: blink-score openness correlates −0.7 to −0.8 with target height.
2. **The first calibration dot was not looked at.**
   - In two sessions the first dot's samples pointed at the screen centre, while the user was reading the instruction line across the top of the screen.
   - With 9 dots, one bad dot moves the whole fit. Leaving that dot out changed the horizontal evaluation error from 56 to 105 px.
3. **Posture changed during calibration.** In the distance session, calibration covered face scales 0.078–0.124 and pitch −12° to +19°, while evaluation was at 0.089 and about 4°. Head and eye effects are confounded in a 9-dot fit.
4. **Head terms did not generalize.**
   - The learned yaw and face-position terms made the head-movement session worse: horizontal 63 → 118 px.
   - No estimator compensated the large head turns of that session: 200–390 px error while the head moved.
5. **Partly closed eyes.** Once openness is a vertical input, a squint or the slow recovery of the blink score looks like a downward look. During and after blinks the point jumped 300–800 px.
6. **Ruled out:**
   - Mirroring: horizontal sign and scale are right (iris offset correlation −0.93 with x).
   - DPI and screen mapping: logical pixels throughout, the same in the recorder and the app; mapping tests pass.
   - Viewport: the Short rectangle comes from the preview widget.
   - The quality gate: it was not too strict. Coverage was 100 % in every evaluation pass, and raising the openness minimum to 0.85 changed nothing.
   - The temporal filter was not the cause of the error.

## Candidates (CP 79.1–79.3)

The same calibration data and scoring were used for every candidate. Fixation error is the median in px; "Third" is the share of dots in the right vertical third.

| Estimator | normal | head movement | distance (untouched) | Third (n / u / d) |
|---|---|---|---|---|
| A0 Brief 011 physical ray | 202 | 246 | 477 | 0.17 / 0.42 / 0.42 |
| A1 Brief 011 affine regression | 228 | 338 | 406 | 0.08 / 0.17 / 0.25 |
| B0 affine + head position | 206 | 267 | 410 | 0.25 / 0.25 / 0.25 |
| C radial-basis kernel ridge | 187 | 208 | 350 | 0.42 / 0.42 / 0.33 |
| D hybrid: physical ray + ridge correction | 163 | 189 | 252 | 0.58 / 0.33 / 0.33 |
| E region (nearest calibration dot) | 331 | 378 | 437 | 0.17 / 0.33 / 0.33 |
| B1 per axis, vertical from the lid offset | 254 | 264 | 273 | 0.17 / 0.17 / 0.17 |
| B2 per axis, vertical from openness | 168 | 197 | 233 | 0.42 / 0.33 / 0.33 |
| B3 per axis, vertical from openness + lid offset | 164 | 163 | 261 | 0.42 / 0.42 / 0.17 |
| B4 per axis + head terms | 189 | 209 | 248 | 0.58 / 0.33 / 0.42 |
| **B5 Engine 2.0** (per axis, inputs chosen on the calibration) | **164** | **163** | **261** | 0.42 / 0.42 / 0.17 |

**Selection.**
- B5 was chosen on the development sessions, where B3/B5 had the lowest error (164 / 163).
- B5 equals B3 on these recordings, because the richer input sets need the eye details the old recordings lack.
- On the untouched session D (252), B2 (233) and B4 (248) came out slightly lower. Switching after seeing the untouched result would be tuning on it, so the choice stands and the observation is reported.

**F, a pretrained appearance-based model:**
- Not evaluated. The recordings contain no eye images, so no such model could be run on them.
- Candidates found in the literature (MPIIGaze/ETH-XGaze-trained networks) have research-only licences or need eye crops at a resolution and pose range the webcam path does not give.
- Training a network on three personal recordings would be overfitting.
- **Status: rejected for this run; revisit only with a licensed model and recordings with eye crops.**

## Engine 2.0 against Brief 011 (CP 79.4, 21)

| | normal | head movement | distance (untouched) |
|---|---|---|---|
| Fixation error | 202 → **164 px (−19 %)** | 246 → **163 px (−34 %)** | 477 → **261 px (−45 %)** |
| Single observations | 209 → 161 (−23 %) | 236 → 179 (−24 %) | 463 → 270 (−42 %) |
| Live engine, shown point, evaluation pass | 222 → 160 (−28 %) | 255 → 179 (−30 %) | 460 → 268 (−42 %) |
| Left-right | 48 → 56 | 46 → 63 | 204 → 150 |
| Up-down | 191 → **121** | 186 → **135** | 407 → **207** |
| Bias (x / y) | −20/+53 → −39/+75 | −11/−116 → 0/−44 | +97/+407 → +151/−1 |
| Right vertical third (12 dots) | 2 → 5 | 5 → 5 | 5 → **2** |
| Right ninth | 2 → 5 | 4 → 4 | 1 → 2 |
| Error / Short size | 0.27 → 0.25 | 0.29 → 0.21 | 0.69 → 0.36 |
| Corners | 420 → 340 | 423 → 305 | 639 → 381 |
| Coverage, evaluation pass | 100 % → 100 % | 100 % → 100 % | 100 % → 99.7 % |
| Coverage, corners | 100 % → 80 % | 100 % → 100 % | 100 % → 98 % |
| Cost per observation | 23 → 48 µs | 23 → 46 µs | 33 → 97 µs |

**Direction of the change.**
- The improvement is almost entirely vertical (−27 % to −49 %).
- Horizontal error is slightly worse on the development sessions (+8 / +17 px) and better on the untouched one.
- The lower coverage at the corners is the calibrated-range check: corners lie beyond the calibrated dots, so extrapolated points are hidden instead of shown.

**Against the Brief 012 targets:**
- **≥ 30 % error reduction: met in 2 of 3 sessions**, including the untouched one (−45 %); the first session reached −19 %.
- **90 % right vertical third: not met** (17–42 %).
- **85 % right ninth: not met** (17–42 %).

The point is now about twice as useful as before for "upper or lower half", but not reliable for thirds.

## Head pose (CP 79.5)

Live engine replay, centre dot, error of the shown point and the share of observations shown:

| Pass | normal | head movement | distance (untouched) |
|---|---|---|---|
| Head moving, eyes fixed | 45 → 37 px (100 %) | 318 → 208 px (59 %) | 526 → 92 px (44 %) |
| Leaning back | 557 → 505 (75 %) | 260 → 74 (100 %) | 522 → 129 (35 %) |
| Leaning in | 459 → 411 (49 %) | 606 → 466 (98 %) | 170 → 121 (65 %) |

**What happens during head movement:**
- Large head movements now mostly *hide* the point (outside the calibrated range) instead of showing a wrong one. That explains the lower shown shares.
- Learned head terms were rejected (point 4 above).
- Head movement remains the largest open gaze problem.

## Binocular fusion and quality gate (CP 79.6, 79.8)

- Separate right/left offsets beat their mean for horizontal (B1–B5 use ohR and ohL).
- Per-eye vertical inputs did not help.
- The two-eye disagreement rejection (0.18 eye widths) rejected 1 of 6,600 recorded observations, so it costs nothing.
- The openness gate (0.45) costs no coverage. Its threshold sweep from 0.3 to 0.85 changed coverage by under 1 % and error by under 2 px.
- **Added:**
  - the calibrated-range check: inputs more than half their calibrated range outside it give "outside the calibrated range";
  - a 0.2 s blink hold-off.
- **Rejected:** a blink-onset detector (openness falling 0.08 below its 0.3 s peak). It had no effect on the blink passes and cost 2–8 % coverage in the head-movement session. The post-blink errors come from eyes staying narrower after blinking, which no blink detector sees.

## Filtering (CP 79.7)

At the app's face rate (15/s); medians over sessions.

| Filter | Jitter of the shown point (n / u / d) | Time to pass the midpoint after a jump | Added delay vs none |
|---|---|---|---|
| none | 35 / 15 / 31 px | 0.36 / 0.39 / 0.36 s | — |
| Brief 011 fixation (jump 350) | 31 / 23 / 24 | 0.44 / 0.45 / 0.43 | +65 to +80 ms; one jump not followed in the untouched session |
| EMA 0.15 s | 32 / 13 / 30 | 0.42 / 0.45 / 0.50 | +60 to +140 ms |
| median of 5 | 43 / 12 / 35 | 0.49 / 0.53 / 0.48 | +125 to +140 ms |
| Kalman (constant velocity) | 64 / 62 / 44 | followed only 3–4 of 7 jumps | rejected |
| One Euro 1.0 / 0.02 | 30 / 12 / – | 0.36 / 0.39 | 0 |
| confirmed One Euro (jump 150) | 28 / 11 / 27 | 0.45 / 0.45 / 0.43 | +65 to +90 ms |
| **One Euro 0.6 / 0.01 (Engine 2.0)** | **28 / 11 / 27** | **0.36 / 0.39 / 0.36** | **0 ms** |

**How to read the timing:**
- The time to the midpoint includes the eye's own reaction to a moving dot (about 0.2 s) and the camera and model delay. The filter's share is the "added" column.
- **The Engine 2.0 filter adds no measurable delay** and slightly lowers jitter.
- The < 150 ms response target cannot be separated from human reaction time with these recordings. The recorder's camera loop also blocks on reading the camera, which the app's capture thread does not.

**Drift and recovery:**
- Drift was measured only as cross-session use of a calibration:
  - calibrated on "normal", used on "head movement": 272 px;
  - the reverse: 156 px;
  - with Brief 011: 243 / 186 px.
- A calibration does not carry over reliably between sessions, which is why the app re-checks the face position (see Calibration 2.0).
- Return after looking away (time until within 200 px): 2.1–2.3 s in the development sessions with Engine 2.0, against 0.9 s / never with Brief 011.

## Answers

**Why was the experience poor?**
- Vertical gaze was measured against the lids, which follow the eye, so the up-down position was close to random.
- A first calibration dot nobody looked at, posture changes during calibration and head movement added large errors.

**What improved real observations?**
- Separate horizontal and vertical models, with openness plus the lid offset for vertical: −27 % to −49 % vertical error.
- Per-eye horizontal offsets.
- Dropping learned head terms.
- One Euro filtering instead of the fixation filter: no added delay.
- Hiding out-of-range inputs.

**How much?** Fixation error −19 %, −34 % and −45 % (the last on the untouched session). The vertical third is unchanged or worse in one session.

**Is another gaze run needed?** Yes. The remaining limit is the input: the eye-corner, lid-aperture and look-direction inputs added in this brief (recorded by protocol 2) must be measured on new recordings before the vertical axis can improve further.
