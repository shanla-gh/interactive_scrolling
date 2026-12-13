# Gaze research preparation (Brief 016A, M161)

**Passive only.** Gaze never moves the cursor, clicks, changes a Short, pauses playback or
influences a gesture; there is no gaze navigation, and a public build disables gaze entirely
(`product.py`: `{"gaze": false}` written by `build.ps1 -PublicBuild`; then no gaze engine, no
face inference for gaze, no calibration, no gaze messages). Nothing in this brief changed that.

## 1. Where gaze sits in CVE 1.0

* Gaze consumes the **face landmarks** module's latest result. The module runs only while a
  consumer wants it; gaze is one consumer ("gaze"), next to the clown effect, eye analytics,
  the eye overlay and eye calibration.
* Finding (audit): the gaze engine runs on the **UI thread**. In the combined workload UI
  stalls stayed at 0–1, so it is not urgent, but gaze work competes with painting. 016B item:
  move it to a worker that publishes the latest estimate.
* Diagnostics show the face module's state, rate, per-frame time and result age (measured).

## 2. What the data collection provides (guide D016-G1, G2)

* gaze target sequences with on-screen target positions, screen size and device pixel ratio
  per target (`gaze_target` events);
* sync flashes at start and end (video ↔ screen alignment);
* the gaze calibration in use copied into the recording;
* eyes closed, looking away and off-video prompts (`gaze_eyes_closed`, `gaze_look_away`,
  `gaze_off_video`), mapped to the `gaze` task by `research.sessions` (excluded from hand
  scores).

## 3. Questions for 016B, in order

1. Accuracy per screen region against the target sequences (the existing engine, unchanged).
2. Does accuracy depend on unique fps and brightness (now recorded per frame)?
3. Blink and look-away handling: false gaze points while the eyes are closed or away.
4. Only then: model changes (Gaze Engine 2.0's axis model is the baseline).

## 4. Privacy

Face images, eye-region images, gaze recordings and calibration records are never committed
(`.gitignore`: recordings, reports, screenshots). The lab reads landmarks, not images. Gaze
sharing stays opt-in and off by default.
