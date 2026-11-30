# Computer Vision research lab: Brief 015 (M130–M132)

Status: **implemented and verified with synthetic and historical data.** No new recording of
a person was made in Brief 015 (the brief rules that out). The lab is ready for the
Director's data collection in Brief 016 (`DIRECTOR_DATA_COLLECTION_GUIDE_016.md`).

The lab **observes** the frozen engines. Recognition, thresholds, mappings and the gaze
estimator are unchanged. Nothing derived here feeds production recognition in Brief 015.

## 1. Why raw video

Every earlier benchmark (Briefs 004–014) stored landmarks only. A landmark recording can
replay the gesture engine, but not:

* the **hand tracker** (a better model or a different crop cannot be tried on old data);
* the **camera conditions** (light, blur and distance cannot be checked after the fact);
* **what the person actually did** (a human cannot review a skeleton as reliably as video);
* **new gestures** (circles, double fists), whose ground truth needs a look at the hand.

Raw video plus a time-aligned sidecar makes every future candidate (tracker, engine, new
gesture) testable offline, on the same frames, without asking the Director to repeat
anything.

## 2. Components

| Part | Code | What it does |
|---|---|---|
| Recorder | `research/recorder.py` | raw frames → MJPG AVI segments (60 s, quality 95); `frames.jsonl` sidecar per frame; `events.jsonl`; `meta.json`; `manifest.json` with SHA-256 per file |
| Live session | `research/session.py`, Settings → Privacy & system → Research recording | records the real app: real dispatch, control-mode changes, every action record, markers |
| Prompted protocols | `research/protocols.py`, `scripts/research_record_015.py` | P00–P05, N01, S01, G01, G02; Test Mode (recognized, never dispatched) |
| Reader | `research/replay.py` `RecordingReader` | exact frame lookup by sidecar line; integrity check |
| Video import and replay | `research/replay.py` `iter_video`, `replay`, `thin` | research recordings or ordinary files (.mp4, .mov, .avi, .mkv, .m4v, .webm, HEVC included) through the current tracker and engine, as a dry run |
| Video file import | `scripts/research_import_015.py` | a video file (iPhone `.mov`, other cameras) becomes a research recording with its own timestamps, the current engine's output and the source file's SHA-256; the source is untouched |
| Annotations | `research/annotations.py`, `research/annotator.py`, `scripts/research_annotate_015.py` | intended-gesture labels with confidence classes, kept apart from raw data |
| Dataset | `research/dataset.py`, `scripts/research_dataset_015.py` | development / validation / holdout roles, session groups, frozen-candidate holdout opening |
| Failure analysis | `research/analysis.py`, `scripts/research_analyze_015.py` | suspicious moments with clip windows; scoring against annotations |
| Augmentation | `research/augment.py` | label-correct landmark transforms for development data only |
| Camera benchmark | `scripts/benchmark_camera_015.py` | real delivered and unique fps, timing, inference, storage need (`CAMERA_COMPATIBILITY_015.md`) |

## 3. Recording format (version 1)

```
<root>/<id>/
  meta.json        format, id, purpose, app version, created, clock, camera (requested),
                   video codec / quality / segment length, consent {video, gaze}
  video_000.avi    MJPG, intra-frame: every frame decodes on its own
  video_001.avi    a new segment every 60 s of capture time (a crash loses at most the open one)
  frames.jsonl     one line per camera frame (written or dropped)
  events.jsonl     protocol, prompt, marker, gaze_target, mode, action, note
  manifest.json    written at stop: frames written / dropped, duration, measured fps,
                   segments, error, SHA-256 and size per file
  annotations.json (later, by the annotation tool; not covered by the checksums)
<root>/dataset.json  roles, groups, conditions, file checksums, holdout openings
```

A `frames.jsonl` line:

| Field | Meaning |
|---|---|
| `id` | contiguous frame number from 0 (written and dropped frames alike) |
| `capture_ns` | `time.perf_counter_ns` when the frame arrived from the camera (the pipeline's clock) |
| `sample_ns` | Media Foundation's sample time, when the driver reports one (a driver timestamp, not optical latency) |
| `completed_ns`, `inference_ms` | when processing finished; hand-model time |
| `w`, `h` | delivered frame size |
| `hands[]` | 21 normalized landmarks (`lm`), world landmarks, handedness, score |
| `engine` | status, control track and hand, pose, phase, candidates, rejection (gesture, code, reason, measured, required), events (gesture, decision delay, detector) |
| `segment`, `index` | where the frame is in the video (absent with `"dropped": true`) |

**One clock.** Frames, events, actions (`gesture_ns`, `created_ns`, `dispatched_ns`,
`completed_ns`) and markers all use the same `perf_counter_ns` clock, so they line up
exactly.

**Timing lives in the sidecar, not the AVI.** An AVI stores one nominal rate. Opening
`video_000.avi` by itself reports 30.0 fps; the sidecar of the same recording measured
29.33 fps. Always analyse a recording as a folder (`research_analyze_015.py <folder>`),
never through its AVI.

**Never blocks.** `submit` puts the frame in a bounded queue (90 frames, about 3 s). When
the queue is full, the frame is skipped, and its sidecar line says `"dropped": true` with
its full engine record. Video and sidecar never drift apart. Submitting 200 frames takes
under 0.5 s in the unit test.

**Never overwrites, never deletes.** An existing recording directory is refused. Nothing in
the lab deletes files.

## 4. Consent, privacy and storage

* Raw recording needs explicit consent: `--consent` for scripts, or the per-recording
  checkbox in the app (cleared on every start, never stored). Gaze protocols also need
  `--gaze-consent`. Both are written to `meta.json`.
* A visible REC sign stays in the window while recording. The live recording stops at its
  length limit (10–60 min), when the camera stops or fails, and when the app closes.
* No face identification or biometric matching is done or prepared. Eye-region crops are
  not stored separately. The raw frames contain the face; that is what the gaze consent
  covers.
* Nothing is uploaded. `research_recordings/` is git-ignored. Recordings must never be
  committed (Brief 015 Git rules).
* Action records are stored without their free-text `detail` and `extra` fields, which can
  carry page details.
* **Storage:** real 720p30 webcam frames need **286 MB per minute** (measured), about
  17 GB per hour. `preflight` refuses a recording that would leave less than 5 GB free.
  The writer stops itself if free space falls below 5 GB, and the manifest is still
  written. On this computer drive C: has 22 GB free and E: 806 GB. The record script
  writes to `E:\interactive_scrolling\research_recordings`. The app's default folder is
  on C: and can be changed in the Research recording section.

## 5. Replay

`replay(frames, tracker_factory, engine_factory)` mirrors `core/pipeline.py`:

1. optional inference downscale;
2. `tracker.process`;
3. `TrackingResult`;
4. `MotionAnalyzer`;
5. `GestureEngine`.

It never dispatches anything: there is no dispatcher, browser or network in the path.
`thin(fps=…)` simulates a lower frame rate on the real timestamps, and `thin(drop=…)`
simulates frame loss. The importer never converts a file to 30 fps. Variable frame rate
is kept, as verified with an HEVC `.mov` against ffprobe's presentation times.

**Determinism.** The engine is deterministic given the same landmarks. The MediaPipe tracker
runs in VIDEO mode with timestamps from the recording. Re-running it on the same frames is
expected to give the same landmarks on the same machine; this was not measured across
machines.

## 6. Annotation

The tool (`scripts/research_annotate_015.py <recording>`) shows:

* the frame with its landmarks;
* the engine's pose, candidates and rejection;
* the labels already set;
* the automatically found suspicious moments, double-click to jump.

Keys:

* Space: play;
* arrows: step one frame; Shift + arrows: step one second;
* I / O: in and out point;
* Enter: add the label; Delete: remove it.

Taxonomy (`annotations.LABELS`):

* the four `intended_*` directions;
* `natural_return`, `deliberate_reverse`, `ordinary_activity`;
* `open_palm`, `half_heart`;
* `circle_cw`, `circle_ccw`, `double_fist_right`, `double_fist_left`;
* `ambiguous`, `wrong_prompt`, `unknown`.

Confidence classes: `verified`, `imperfect`, `negative`, `ambiguous`, `capture_failure`.

**The engine's output is never ground truth.** Prompts can be imported only as *drafts*:
class `ambiguous`, source `prompt`. The Director confirms or corrects each one.
Annotations live in `annotations.json`; the video and sidecar are never modified (tested).

## 7. Dataset and holdout protection

* Roles: `development`, `validation`, `holdout`. A **session group** (normally one sitting)
  can never span two roles, so correlated data cannot leak into an evaluation.
* Registration records the SHA-256 of every file. `verify` reports any change.
* `open_holdout(id, frozen_commit, config_hash)` refuses to open without a frozen commit and
  configuration. After the first opening, a *different* candidate is refused: the data is
  then spent. A spent holdout can be moved to development, but can never become an
  independent holdout again, even by a detour through another role (tested).
* The analysis and annotation tools refuse a registered holdout. They also refuse the
  legacy `recordings/holdout/…` files, unless `--final` is given for the frozen evaluation.
  **H013-01 remains spent**; the tools refuse it.

## 8. Failure analysis

`analysis.suspicious(records)` flags moments for human review. These are **suspicions, not
proven failures**:

| Kind | Meaning |
|---|---|
| `missed_then_opposite` | a stroke was rejected, then the opposite direction was recognized within 1.5 s: the onset of the phase lock (a missed up whose return becomes a down) |
| `suppressed_series` | one direction recognized, then two or more strokes of the other direction suppressed as returns within 3 s |
| `slow_decision` | recognized ≥ 0.3 s after the stroke qualified |
| `near_threshold` | rejected at ≥ 85 % of the required value |
| `tracking_loss_fast` | the hand was lost right after moving fast (motion blur suspect) |
| `hand_change` | the control hand changed within 1 s |

`analysis.score(records, annotations)` compares the engine with the annotated intent. It
counts correct, missed, wrong direction, duplicates, commands during natural returns,
commands during ordinary activity, and events outside any label.

**Run on historical data** (development session S13 right, 274 s, landmarks replayed through
the current engine; `reports/b15/analysis_s13_right.json`, local):

* 66 events in total.
* Suspicious moments: 35 missed-then-opposite, 26 suppressed series, 37 fast tracking
  losses, 20 slow decisions, 6 near-threshold rejections, 31 hand changes.
* The known phase lock in `b13_rhythm_up_x6` is found: up strokes rejected (pose not held,
  direction reversed), then a down recognized, then three up strokes suppressed as returns.
  The same pattern appears in `b13_left_x4` (right rejected, left recognized).

These counts show **that the detectors fire where failures are known**. Their precision is
**not measured**: that needs annotated ground truth, which Brief 016's collection will
create. They must not be read as an error rate.

## 9. Augmentation

`augment.mirror`, `time_scale` (0.25–4×), `spatial_scale` (0.5–2×), `jitter` and `drop` work
on landmark records:

* `mirror` swaps the handedness, left / right labels, clockwise / counter-clockwise and the
  double-fist side;
* every output record is tagged `"augmented"`;
* `guard(meta)` refuses holdout data.

Augmented data is not human evidence and is never used for independent evaluation. No model
is trained in Brief 015.

## 10. Verification

| What | Evidence |
|---|---|
| Recorder alignment, drops, torn last line, self-stop manifest, non-blocking submit | `tests/unit/test_research_lab.py` (15 tests) |
| Live session in the real window: consent, REC sign, camera-stop, modes, markers, dataset | `tests/integration/test_research_live.py` |
| Pipeline observer hook sees every frame; a failing observer cannot break processing | `tests/integration/test_pipeline.py` |
| HEVC variable-frame-rate import against ffprobe | `tests/integration/test_research_video_import.py` |
| End-to-end protocol recording (synthetic scene, real tracker): 653 frames, 0 dropped, checksums ok, 29.33 fps measured; replay through the real tracker | `research_record_015.py --synthetic`, `research_analyze_015.py --replay` |
| Annotation window | `screenshots/brief015/annotator_synthetic.png` |
| Live recording UI | `screenshots/brief015/research_*.png` |

**Not verified in Brief 015:**

* a recording of a real person;
* landmark quality on recorded versus live frames;
* MJPG quality-95 artefacts on tracking;
* real iPhone files;
* the marker hotkeys while a browser has focus (registration is the same Windows mechanism
  as the tested emergency hotkey, but was not exercised).

These are the first checks of Brief 016 (guide section "Session 0").

## 11. Brief 015.2 verification (M148)

### Changes

* **Repeated failures** (CP 148.5): a new `repeated_failures` finding. It fires when the same
  directional stroke is rejected three times within 3 s with no success of that stroke
  between them.
* Existing findings, unchanged:
  * `missed_then_opposite`: the Director's main complaint, a missed Up and then its return read as Down;
  * `suppressed_series`: phase lock;
  * `tracking_loss_fast`;
  * `slow_decision`: latency;
  * `near_threshold`;
  * `hand_change`: hand identity.
* Unexpected recognitions during ordinary activity are counted by `score()` against
  annotations. They are not inferred from the engine.
* **Unique frames in recordings and imported videos** (CP 148.2):
  `research_analyze_015.py <recording or video> --unique-frames` decodes the file and reports:
  * delivered fps;
  * unique fps;
  * repeated frames.

  A repeat is a frame where no full-resolution grey pixel differs from the previous frame
  by more than 2. Driver repeats differ by exactly 0. New camera frames carry sensor noise
  across the whole image. Using a maximum rather than a mean keeps a small moving hand on a
  still, denoised background from counting as a repeat.
* **Import**:
  * rotation metadata is applied (exact match with a 90° rotation);
  * `--mirrored` undoes a mirrored front-camera video and records that it did;
  * damaged or undecodable files are refused before a recording folder is created
    (`test_research_video_import.py`).

### Measured camera fact (laptop camera, 30 November 2026, 23:20, room light)

| Requested | Negotiated | Delivered | Unique (new images) |
|---|---|---|---|
| 1280×720 @ 30 | 1280×720 @ 30 | 29.8 fps | **15.1 fps** (89 of 180 frames were exact repeats) |
| 1280×720 @ 60 | 1280×720 @ 30 | 29.9 fps | 15.1 fps |
| 640×480 @ 60 | 640×480 @ 30 | 29.9 fps | 15.1 fps |

These rates were measured in memory; no image was kept. The existing live benchmark
(`benchmark_camera_015.py`) measured the same thing independently: 15.2 unique fps.

* **The laptop camera does not offer 60 fps.**
* In evening room light it repeats every other frame, so the engine then sees about
  **15 real observations per second**. This is consistent with the guide's preflight ("fewer
  than 25 unique fps means too little light").
* A fast flick of about 150 ms then spans about two real observations.
* This was **not** measured in daylight in this run.
* I do not claim it causes the missed strokes. It is a variable Brief 016 must record and
  control for. The guide's pilot now checks unique fps.

### Research readiness gate (CP 148.7)

| # | Will Brief 016 be able to... | Answer | Basis / limit |
|---|---|---|---|
| 1 | Run multiple trackers against identical raw camera frames | **Yes** | `replay(iter_video(rec), tracker_factory, engine_factory)` takes any tracker. Frames are stored intra-frame (MJPG, quality 95), so every tracker decodes the same images. Limit: "raw" means JPEG at quality 95 of the driver's output, not sensor data. |
| 2 | Compare 30 FPS and 60 FPS appropriately | **Partly** | Thinning derives a 30 fps stream from a 60 fps one with real timestamps, and unique-frame counts separate requested, delivered and real rates. The laptop camera cannot deliver 60 fps. 60 fps material must come from the iPhone (imported 1080p60 video or a working live bridge), which has not been verified physically. |
| 3 | Investigate tracking dropout separately from recognition errors | **Yes** | Each frame records hand presence, landmarks and the engine's rejection code (`tracking_lost` is distinct). `tracking_loss_fast` finds dropouts during fast strokes. |
| 4 | Inspect the complete motion lifecycle | **Yes** | Each frame records the engine's phase, candidates with progress, rejection and events. The annotator steps frame by frame, and `missed_then_opposite` clips go straight to the sequence. |
| 5 | Compare gesture intent against engine decisions | **Yes** | Annotations (16 labels, 5 classes including imperfect, ambiguous and capture failure) are kept separate from the engine's output. `score()` reports missed strokes, return commands and false commands. Recognition output is never used as ground truth. |
| 6 | Train justified lightweight temporal models | **Data: yes; training: Brief 016** | Per-frame landmarks plus intent labels, session-level splits, mirror augmentation (development only). No training code exists, and none was written: the brief forbids training production models now. |
| 7 | Evaluate high-resolution eye observations | **Partly** | G protocols record raw face video with gaze consent: laptop 1280×720, iPhone 1080p or 4K when imported. The eye region from the laptop camera is small (tens of pixels wide at 60 cm). Higher resolution depends on iPhone material. Physical iPhone recordings are not verified. |
| 8 | Compare algorithms on ordinary laptop camera data | **Yes** | The D016 protocols use the laptop camera; replay is deterministic per recording. |
| 9 | Preserve untouched independent evaluation sessions | **Yes** | Holdouts (H016-…) are registered with checksums, refused by analysis, replay and annotation without `--final`, and kept out of augmentation. H013-01 stays spent and is not relabelled. |
| 10 | Measure performance without dispatching real browser actions during offline replay | **Yes** | Replay has no dispatcher (`test_replay_runs_the_tracker_without_any_dispatch`). |

**Readiness:** Brief 016 can begin meaningful research once the Director supplies the
essential recordings (guide tier "Essential"). Questions 2 and 7 depend on iPhone material,
whose physical path is prepared but not verified.
