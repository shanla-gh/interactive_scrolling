# Computer Vision Engine 1.0 (Brief 016A, M153–M154)

Status: **implemented** (0.16.0a1). The engine is a composition of the existing, tested
pieces, not a rewrite: recognition results are bit-for-bit unchanged (regression gate, five
configurations, no regression), and the live pipeline costs the same as before (measured,
section 6).

## 1. Why an engine

Before Brief 016A, the vision code worked but had no owner. The main window built the
pipeline and two auxiliary workers by hand, each feature switched workers on and off
directly, replay re-implemented the per-frame hand path, and nobody could answer "what is
running, at what rate, for whom?". The audit (section 2) found three real defects that came
from exactly that.

## 2. Architecture audit (M153.1)

| Area | Finding | Consequence | Action |
|---|---|---|---|
| Duplicate processing | `research/replay.py` had its own copy of the inference-input downscale and built `MotionAnalyzer()` with **default** settings, while the live app passes the user's settings | an offline replay could disagree with the live app on the same frames | one per-frame path: `cve/hand_stage.py`, used by both; replay accepts the app's motion settings (research analysis keeps the defaults for reproducibility); `test_cve_hand_stage.py` |
| Coupling | Broadcast overlay and Studio "background removed" sharing both switched the segmentation worker with `set_enabled(bool)` | hiding the Broadcast overlay switched segmentation **off** under an active background-removed share; share frames then stopped (fail-safe: no raw frame leaked) | per-consumer demand: `set_consumer(module, consumer, wanted)`; regression test |
| Diagnostics | `_performance_summary` called the `gesture_ms_mean` property as a method | "Copy diagnostics" always raised `TypeError`; nothing was copied | fixed; regression test |
| Diagnostics | the camera and eye detail texts moved into the Tracking tab (three-tab console), but their refresh waited for tabs named "Camera" / "Eye tracking" | both details stayed empty since that change (6649c7d) | fixed; regression test |
| Threading | capture thread → bounded mailbox (2) → processing thread; optional workers on frame taps after hand tracking, rate-limited to 15/s | correct; latest-value semantics bound latency | kept |
| Threading | the gaze engine runs on the **UI thread**, pulling the face worker's latest result | gaze work competes with painting; measured UI stalls stayed at 0–1 in the combined workload | recorded, not changed (gaze is passive research; moving it is a 016B item) |
| Frame truth | the pipeline measured delivered fps only; repeated (padded) frames were invisible to the app | a camera padding 15 real images to 30 fps looked like 30 fps | `cve/camera_truth.py` (section 4) |
| Layering | vision code imports no UI, actions, integrations or storage | good | now enforced for `cve` by `tests/unit/test_architecture.py` |

## 3. Layers

```
                    ┌──────────────── Action Router (actions/) ─────────────────┐
                    │ permissions, playback, browser, acknowledgements, effects │
                    └───────────────▲───────────────────────────────────────────┘
                                    │ GestureEvent (only)
┌─────────────────────────── Computer Vision Engine (cve/) ───────────────────────────┐
│ Shared camera & temporal layer   camera thread · LatestValueMailbox(2) · frame truth │
│ Hand perception                  HandStage: inference input → tracker → TrackingResult│
│ Motion & gesture intelligence    MotionAnalyzer → GestureEngine (unchanged)           │
│ Optional modules (frame taps)    face landmarks · person segmentation (15/s, on demand)│
│ Gaze (passive, research)         consumes face results; never dispatches              │
└──────────────────────────────────────────────────────────────────────────────────────┘
                    research/ (lab, replay, recorder) uses the same HandStage
```

* **Module independence.** Optional modules receive a read-only view of the frame after hand
  tracking; a failing optional module never stops hand processing (tested).
* **Demand.** A module runs while at least one consumer wants it. Consumers today:
  segmentation — "broadcast", "studio sharing"; face — "clown effect", "eye analytics",
  "eye overlay", "gaze", "eye calibration".
* **Action Router separation.** The engine produces `GestureEvent`s and nothing else. It holds
  no TikTok, Instagram or YouTube adapter; platforms live behind the action registry.
  The architecture test forbids `cve` → `actions`, `integrations`, `storage`, `ui`,
  `visualization`, `services`, PySide6 and MediaPipe imports.

## 4. Frame truth (M154)

`cve/camera_truth.py`:

* `RepeatDetector`: a frame is a repeat only if it is **bit-identical** to the previous one
  (strided comparison first, full comparison only when the stride matches). A reused buffer
  cannot be verified and is counted separately, never as a repeat.
* `FrameRateMonitor` (3 s window): driver-reported fps, delivered fps, **unique** fps, repeat
  share, longest repeat run, host arrival intervals (median / p95 / max), driver sample
  interval, approximate brightness (no calibrated light claim).
* Every `ProcessedFrame` carries `repeat`, and research recordings store it per frame.
  Repeated frames are still processed: the app does not drop them (that would change
  recognition timing). The lab can now *measure* what repeats do (`dup15` degradation).

Cost: 0.10 ms per new 1280×720 frame, 0.32 ms for an exact repeat (full compare), on the
capture thread (`reports/b16a/repeat_detector_cost.txt`).

## 5. Status presentation (M163)

Diagnostics → Tracking shows the engine with measured values only:

```
Vision engine (CVE 1.0)
  Camera             running      core      30.0/s  15.0 unique of 30.0 delivered
  Hand perception    running      core      30.0/s  25.4 ms per frame  result age 31 ms
  Motion & gestures  running      core      0.041 ms per frame
  Face landmarks     off          optional
  Segmentation       off          optional
Frame truth (last 3 s, 90 frames)
  Driver reports  30.0 fps
  Delivered       30.0 fps
  Unique          15.0 fps (50 % exact repeats, longest run 1)
  ...
  Many frames are exact repeats: the camera is padding (often too little light).
```

(Example values.) A value that was not measured is shown as "-" or omitted, never estimated.
"Copy diagnostics" includes the same data (`vision_modules`, `frame_truth`).

## 6. Measured cost (M165)

Identical input — the public MediaPipe sample photograph moved along a known path at 30 fps,
1280×720 — through the real `VisionPipeline` and the real hand landmarker, legacy (9bb8c47) vs
unified (this brief), the same script (`scripts/bench_cve_016.py`), 30 s each, alternating:

| | processed fps | latency p50 / p95 / p99 ms | inference p50 ms | CPU (machine) | RSS max |
|---|---|---|---|---|---|
| legacy | 29.95 | 31.8 / 64.3 / 81.0 | 25.7 | 5.4 % | 496 MB |
| unified | 30.02 | 29.4 / 53.9 / 65.5 | 25.4 | 5.2 % | 493 MB |
| legacy, padded camera | 29.98 | 31.1 / 57.5 / 71.7 | 25.7 | 5.0 % | 493 MB |
| unified, padded camera | 29.95 | 31.0 / 53.0 / 64.0 | 25.9 | 5.0 % | 498 MB |

Single runs: the differences are within run-to-run variation. **Conclusion: no measurable
cost**, not "faster".

## 7. Not done (recorded for 016B)

* Gaze engine off the UI thread.
* A tracker abstraction beyond `HandLandmarkSource` (MediaPipe is the only production tracker;
  `TRACKER_COMPARISON_016.md`).
* Engine-level recording of module timings into research sessions.
