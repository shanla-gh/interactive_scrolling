# Screen-space gaze engine (Gaze Engine 2.0, Brief 012; history: Brief 011)

## Gaze Engine 2.0 (Brief 012)

Measured on the Director's three labelled recordings: `docs/benchmarks/GAZE_BENCHMARK_012.md`
and `CALIBRATION_BENCHMARK_012.md`. **The changes from Brief 011:**

| Stage | Brief 011 | Engine 2.0 | Why (real data) |
|---|---|---|---|
| Estimator | physical ray | `gaze/axis_model.py`: one calibrated ridge per screen axis. Horizontal: right and left iris offsets. Vertical: blink-score openness plus the lid-relative offset. Richer sets are used only when every calibration sample has the eye details and the calibration's own leave-one-dot-out error improves by more than 15 % | The vertical offset measured against the lids carried no signal; fixation error −19 / −34 / −45 % |
| Head terms | in the ray geometry | none (yaw / face position rejected) | Learned head terms made the head-movement session worse |
| Eye details | – | `EyeDetail`: iris against the eye-corner line, lid aperture from three lid pairs, iris radius, look-direction blendshapes (recorded, used when present) | The corners are fixed to the skull; the lids are not |
| Range | any point within one screen beyond the edges | inputs more than half their calibrated range outside it give "outside the calibrated range" | Squints and blink recovery read as "looking down" |
| Blinks | gated frames only | plus a 0.2 s hold-off after a closed-eye frame | The blink score recovers over several frames |
| Filter | fixation filter (+65–80 ms per jump) | One Euro (min cutoff 0.6 Hz, beta 0.01) | No measurable added delay, similar jitter |
| Calibration | 9 dots | 13 shuffled dots after a 2 s lead-in; counter in a corner | The first dot was not looked at |
| Feedback | quality label | measured problems: head movement, lighting, camera placement, insufficient samples | |
| Viewing position | screen / camera change | plus a hint when the average face scale or position differs from the calibration's (never adapted) | Calibrations did not carry over between sessions |

The recorder (protocol 2) records the eye details, the app's camera format and a Short
viewport, so the next gaze run can measure the corner and blendshape inputs. Saved Brief 011
calibrations still load (`kind` `physical`); the result text asks for a recalibration.

The pipeline diagram below is the Brief 011 one. Engine 2.0 changes only its `models.py`
(now `axis_model.py`) and `filters.py` steps; mapping, heatmap, layer and sharing are unchanged
except that a Short change now always clears the trail.


Passive only. Nothing here can move the cursor, click, change tabs, pause playback, dispatch
an action or influence a gesture. The gaze point is drawn, optionally shared with a friend in
Doomscroll Together, and otherwise discarded. Active gaze control is postponed until after
v1.0 (scope lock).

**Accuracy status: no person was measured in Brief 011.** All accuracy figures in this project
so far come from a synthetic simulator and show how the methods compare, not how accurate
the estimate is for a real person. Real accuracy is measured with the in-app accuracy check or
`scripts/record_gaze.py` (see `docs/guides/EYE_CALIBRATION.md`).

## Pipeline

```
camera frame (720p, ~30 fps)
  -> face worker (MediaPipe Face Landmarker, 640 px copy, <= 15 per second, own thread)
  -> gaze/features.py      eye features + quality gate               (UI thread, ~0.07 ms
  -> gaze/models.py        calibrated physical-ray estimate             for all three steps)
  -> gaze/filters.py       fixation filter
  -> gaze/engine.py        state machine, staleness
  -> gaze/mapping.py       screen point -> Short (u, v, inside)       ui/gaze_controller.py
  -> gaze/heatmap.py       time-weighted heatmap(s)
  -> ui/gaze_layer.py      marker, trail, heatmap drawn over the Short (ui/preview_view.py)
  -> integrations/coop/gaze.py   optional sharing of (u, v) with a friend
```

The face worker runs only while something needs it (clown, eye analytics, eye overlay, a gaze
view other than *Off*, or gaze sharing). A failure anywhere in the gaze path switches the gaze
display off, says so in Diagnostics and leaves the camera, gestures and preview running
(`GazeController.on_frame`, `PreviewView` paint; tested in `test_gaze_workflow.py`).

## Features (`gaze/features.py`)

Per eye, from the 478 landmarks of the unmirrored frame (the mirror applies to drawing only):

| Feature | Definition |
|---|---|
| `offset_h` | iris centre relative to the midpoint of the eye corners, in eye widths, along the corner line (head roll removed) |
| `offset_v` | iris centre relative to the eyelid midpoint, perpendicular to the corner line, in eye widths |
| `openness` | 1 - the face model's blink score for that eye (`eyeBlinkRight` / `eyeBlinkLeft`) |

Per face: head yaw and pitch from the facial transformation matrix, roll from the eye-corner
line, face position (`face_x`, `face_y`, image fractions) and face scale (inter-ocular
distance / image width, a distance proxy).

**Quality gate** (an observation is used only if all hold; otherwise the reason is reported):
both eyes open (`openness >= 0.45`), face large enough (`face_scale >= 0.05`), head turned less
than 35 degrees sideways and 30 degrees up/down, and the two eyes agree (`|offset_h_right -
offset_h_left| <= 0.18`; 0.10 rejected 44 % of synthetic observations without improving the
estimate). Rejected observations never reach the heatmap.

## Estimator (`gaze/models.py`): physical ray, calibrated

Selected after comparing seven estimators (`docs/benchmarks/GAZE_BENCHMARK_011.md`):

1. Eye position in centimetres from the face position and scale: inter-pupillary distance
   prior 6.3 cm, focal length prior 0.75 image widths -> distance and lateral position.
2. Gaze direction = head angle + k x eyeball rotation, eyeball rotation = asin(offset / 0.42)
   (iris offset in eye widths, eyeball radius in eye widths).
3. Intersect the ray with the screen plane (camera on the screen's top edge); convert to
   pixels with the screen's physical size (`QScreen.physicalSize`, fallback 37.8 px/cm).
4. Calibration fits, per axis, an offset and the iris gain k (grid 0.5-2.5) to the 9 dots and
   a 3 s head sweep (eyes on the centre while the head moves), which constrains the head
   terms the dots alone cannot separate.

Why: head movement is the dominant failure of a regression on iris offsets (an affine fit
learns "iris offset at this head pose"). The physical model keeps head and eye contributions
apart; in simulation its fixation error stays at 116-157 px when the person moves or turns,
where the affine fit rises to 183-322 px. Its weakness is half-closed eyes (248 vs 205 px),
where the iris offset is measured against a lid that has moved.

Both eyes are averaged (the binocular model that fits each eye separately lost 40-60 % of
observations to disagreement and was not better).

## Temporal filter (`gaze/filters.py`): fixation filter

The point is the mean of the current fixation (at most 1 s). A new fixation starts when two
consecutive samples are more than 350 px from it (scaled up with the measured noise), or when
the mean of the last 4 samples is more than 0.6 x that distance away (smaller saccades). One
outlier never moves the point; a gap longer than 0.35 s restarts it.

Low-noise simulation: steady error 86 px, jitter 23 px, latency 0.13 s (unfiltered: 155 px,
158 px jitter). Rejected: exponential smoothing (more jitter or more lag), median of 7 (lag),
One Euro (jitter 100-200 px at webcam noise), constant-velocity Kalman (lags behind every
saccade; reached the new target in 18 % of transitions), separate head-pose smoothing (mixed,
no consistent gain).

## States (`gaze/engine.py`)

`off`, `calibration required`, `tracking`, `low quality` (gate reason), `unavailable` (no face
for 0.5 s). A point more than one screen size outside the screen is a model failure (`low
quality`), not looking away. The marker disappears after 0.5 s without a usable observation
and is never extrapolated.

## Calibration (`gaze/calibration.py`, `gaze/calibration_store.py`, `ui/gaze_calibration.py`)

* 9 dots (1.6 s each, the first 0.6 s skipped) + 3 s head sweep: about 25 s, full screen on
  the screen that shows the app, Esc cancels.
* Outliers per dot are removed (median absolute deviation, limit 3.5); a dot needs 4 usable
  observations and 7 of 9 dots must be usable, otherwise the calibration is refused with the
  reason (gate rejections, no face).
* The leave-one-dot-out error is shown as an *estimate from the calibration dots themselves*,
  never as accuracy.
* Stored in the data folder as `gaze_calibration.json`: the model parameters, the screen
  (name, geometry, scale, physical size), the camera resolution and aggregate figures. No
  images, landmarks or per-observation gaze points. *Delete calibration* removes it.
* Validity: a changed screen arrangement, resolution, scaling or camera makes it invalid; the
  app says why and asks for a new calibration instead of drawing a wrong point.

## Accuracy check

A separate run on 12 points that are never calibration points (including near-corners) plus a
3 x 3 grid inside the Short (shifted away from calibration points), in random order, about
35 s. Reported: per-observation and per-fixation median / p90 error in pixels and as a share of
the diagonal, 3 x 3 screen-region accuracy, inside-the-Short accuracy, error relative to the
Short and region accuracy inside the Short, tracking availability, a quality label. The
heatmap's blur uses the measured error relative to the Short.

## Mapping to the Short (`gaze/mapping.py`)

Global logical pixels -> preview widget (`mapToGlobal`) -> the Short's drawn rectangle
(`PreviewView.frame_rect()`) -> `u, v` in [0, 1] inside the Short; outside the Short is
`inside = False` (shown as "Gaze: outside the video", not drawn, not counted); no estimate is
*invalid* and is drawn nowhere. Windows display scaling is handled by Qt's logical pixels;
calibration and mapping use the same coordinate system (tested with offsets and scaling in
`test_gaze_estimation.py`).

## Display (`ui/gaze_layer.py`)

* **Point:** a ring with a cross, labelled *You*; a soft disc shows the measured uncertainty.
* **Trail:** the last 0.3-5 s (setting), broken at gaps, fading with age.
* **Heatmap / point + heatmap:** see `docs/architecture/HEATMAP.md`.
* Friend (Doomscroll Together): a blue square marker with the friend's name.
* Painting costs 0.2-1.3 ms median per frame (`docs/benchmarks/PERFORMANCE_011.md`).

## Privacy

No camera image, face image, landmark array or gaze history leaves memory or is stored.
`scripts/record_gaze.py` is the only thing that writes gaze features to disk, and only when the
Director starts it explicitly (`recordings/gaze/`, not committed). Details:
`docs/architecture/PRIVACY_AND_SECURITY.md`.
