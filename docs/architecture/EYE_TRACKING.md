# Passive eye tracking (Briefs 009-011)

Passive only: nothing in this document can trigger, move, click, pause, switch or influence
any action or gesture mapping. Active gaze control is postponed until after v1.0.

## Pipeline

One face model for everything (MediaPipe Face Landmarker: 478 landmarks including iris
centres, blink blendshapes, facial transformation matrix), on a 640-pixel copy at up to 15 fps
in its own worker, **only** while the clown effect, eye analytics, the eye overlay, a gaze view
on the Short or gaze sharing is on (Brief 011: also when one of these was saved and the app
starts).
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

## Screen gaze point, calibration, accuracy check, heatmap (Brief 011)

Brief 011 replaced the Brief 010 accuracy check (`ui/gaze_check.py`,
`wellbeing/gaze_calibration.py`) with a screen-space gaze engine in `gaze/`: a calibrated
physical-ray estimate, a fixation filter, a separate accuracy check, mapping into the Short,
a live gaze point, trail and heatmaps, and optional sharing in Doomscroll Together. The face
worker above is its only input; the engine adds about 0.07 ms per face result.

* Architecture: `docs/architecture/GAZE_ENGINE.md`
* Heatmap: `docs/architecture/HEATMAP.md`
* Sharing protocol: `docs/architecture/COOP_GAZE_PROTOCOL.md`
* User procedure and Director recording tool: `docs/guides/EYE_CALIBRATION.md`
* Evidence (synthetic): `docs/benchmarks/GAZE_BENCHMARK_011.md`,
  `docs/benchmarks/HEATMAP_BENCHMARK_011.md`

The Brief 010 decision ("no gaze point or heatmap without measured accuracy") was revised by
Brief 011, which asked for both: they are drawn with their measured uncertainty (a soft disc
around the point, a heatmap blur set from the accuracy check), labelled as estimates, and
remain display only. **Real accuracy for people is still unmeasured**; the in-app accuracy
check and `scripts/record_gaze.py` measure it.

## Analytics (unchanged, reviewed)

Screen-facing / looking-away / unknown durations, blinks (only when sampling >= 10 Hz), blink
rate per screen-facing minute, share of known time, longest screen-facing period; daily totals
only, local, optional, clearable. Unknown (no face, ambiguous, eyes closed, gaps) is never
counted as away. Wrapped shows an optional "Eyes (estimated)" line with the unknown time.
These are estimates of head and eye orientation, not attention, engagement or wellbeing.
