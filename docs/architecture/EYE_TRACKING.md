# Passive eye tracking (Brief 009)

Passive only: nothing in this document can trigger, move, click, pause, switch or influence
any action or gesture mapping. Active gaze control is postponed until after v1.0.

## Pipeline

One face model for everything (MediaPipe Face Landmarker: 478 landmarks including iris
centres, blink blendshapes, facial transformation matrix), on a 640-pixel copy at up to 15 fps
in its own worker, **only** while the clown effect, eye analytics or the eye overlay is on.
No additional model was added.

| Quantity | Kind | Source |
|---|---|---|
| eye contours, iris centres | measured (landmarks) | face model |
| eye openness | model output | blink blendshapes |
| head yaw / pitch | estimated | facial transformation matrix (`face_tracker.head_angles`) |
| head roll | estimated | angle of the eye-corner line (`wellbeing/gaze.py`) |
| iris offset per eye | measured relative position | iris vs eye corners / eyelid midpoint, in eye widths |
| gaze direction | **estimate** | head yaw/pitch + eyeball rotation asin(offset / 0.42 eye widths) |
| quality 0-1 | heuristic | eye openness x head turn (full below 30 deg, zero at 50 deg) x eye size |

The gaze direction is an approximation in degrees, not a measured 3-D ray: a webcam provides
no eye depth, no per-person eyeball model and no infrared corneal reflection.

## Eye and gaze overlay

`visualization/eye_overlay.py`, optional (*Eyes* under the camera, Settings -> Eye tracking,
or Settings -> Broadcast), in the camera view and the Broadcast overlay, independent of the clown:
thin eye outlines, iris dots, one thin vector per eye and a combined arrow from between the
eyes. Vector opacity follows the quality; below 0.35 the vectors are hidden and the outlines
turn grey with "gaze: low tracking quality"; after 0.3 s without a face everything disappears.
The direction is smoothed for display only (120 ms). Renders on a synthetic face:
`scripts/render_gaze_overlay.py`.

## Gaze accuracy check (Brief 010)

**Settings -> Eye tracking -> Measure gaze accuracy...** runs the measurement inside the app
(`ui/gaze_check.py`), sampling the app's own face-landmark worker. The camera is already open,
so no second capture is needed.
* **Targets:** a full-screen sequence of 18 dots, 2 s each (about 40 s). There are 9
  calibration points, 8 *different* evaluation points and the centre again for drift. Each
  dot's first 0.6 s is skipped, and each face result is counted once.
* **Scoring** (`wellbeing/gaze_calibration.py`, shared with
  `scripts/evaluate_gaze_calibration.py`): models are fitted on calibration samples only and
  scored on evaluation samples only. The three models are `affine_9` (all 9 points),
  `affine_5` (corners and centre: the shorter procedure, compared on the same evaluation
  points) and `quadratic_9`.
* **Reported figures:**
  * median / p90 pixel error and error as a share of the screen diagonal;
  * 3 × 3 region accuracy;
  * tracking availability (usable samples / all samples, i.e. coverage) and unknown samples;
  * drift at the centre;
  * duration.
* **Storage:** only these aggregates are saved, under `gaze_accuracy/` in the data folder. No
  images, landmarks or gaze coordinates are kept.
* **Passive:** the check never moves the cursor, clicks or changes anything; Esc cancels.
* **Tests:** `test_gaze_check.py` and `test_evaluation_scripts.py` check the mechanics with a
  synthetic source that maps targets to features. That is **not** an accuracy result.

**Measurement status: no person was available in Brief 010, so real gaze accuracy remains
unmeasured.** Head-movement sensitivity can be measured by repeating the check after moving
the head (`docs/milestones/BRIEF_010_VALIDATION.md`).

## Passive gaze point and heatmap: decision

* **Not implemented (blocked):** an on-screen gaze point and a coarse-region heatmap. Without
  measured accuracy they would present precision that may not exist (CP 62.4, 62.5).
* **Planned criterion:** once checks with real people show the right 3 × 3 region reliably
  (for example ≥ 80 % region accuracy at a median error below 15 % of the diagonal across
  several sessions), an optional, display-only region indicator can be considered.
* **If added later, it may never:** move the cursor, click, change tabs, pause playback,
  dispatch actions or affect gestures (scope lock).

## Analytics (unchanged, reviewed)

Screen-facing / looking-away / unknown durations, blinks (only when sampling >= 10 Hz), blink
rate per screen-facing minute, share of known time, longest screen-facing period; daily totals
only, local, optional, clearable. Unknown (no face, ambiguous, eyes closed, gaps) is never
counted as away. Wrapped shows an optional "Eyes (estimated)" line with the unknown time.
These are estimates of head and eye orientation, not attention, engagement or wellbeing.
