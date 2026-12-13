# Hand tracker comparison (Brief 016A, M155)

**Preliminary.** One public photograph, moved rigidly in the image plane; no finger
articulation, no depth change. It tells us what to measure on Brief 016B video, not which
tracker is best.

## 1. Candidates considered

| Candidate | Status | Reason |
|---|---|---|
| **MediaPipe Hand Landmarker, VIDEO mode** | production; measured | temporal tracking (the landmark model follows the previous hand box; the palm detector runs only when the hand is lost) |
| MediaPipe Hand Landmarker, IMAGE mode | measured | detection on every frame: shows what temporal tracking buys and costs |
| MediaPipe at inference width 640 / 480 / 320 | measured | the app downsizes before inference (`inference_max_width`) |
| Optical-flow gap filler (LK on landmarks between detections) | **idea, not built** | could bridge short dropouts; the measured dropouts (section 3) come from blur, where flow also fails |
| Other open models (e.g. OpenPose-family, RTMPose-hand, HaMeR) | **not adopted** | large frameworks (PyTorch / ONNX runtimes, GPU-oriented) for a Windows CPU app; the brief excludes massive frameworks and paid or cloud services |

The comparison interface is `cve.hand_stage.HandLandmarkSource` (`process(image_rgb,
timestamp_ms) -> hands`): any tracker implementing it can be measured by
`scripts/tracker_lab_016.py` on identical frames and, later, replayed through the research lab.

## 2. Method (`scripts/tracker_lab_016.py`)

The public MediaPipe sample photograph (`tests/.cache/woman_hands.jpg`, the test suite's public
fixture; no person from this project) on a 1280×720 canvas, moved along a **known** path at 30 fps:
1 s rest, then vertical strokes. Conditions: rest; rest with sensor noise (σ 4); slow strokes
(120 px, 1.2 s); fast strokes (160 px, 0.5 s); fast strokes with motion blur along the motion
(an exposure-long smear). The reference hand's landmarks at rest plus the known displacement
are the truth. Measured: detection of the reference hand, median landmark error (px at 1280),
fingertip jitter at rest, inference latency (CPU idle, nothing else running).

## 3. Results (`reports/b16a/tracker_lab.json`)

| candidate | condition | detected | error p50 / p95 px | jitter px | latency p50 / p95 ms |
|---|---|---|---|---|---|
| VIDEO 640 | rest / noise | 1.00 / 1.00 | 1.0 / 1.0 · 1.5 / 1.7 | 0.08 · 0.14 | 13.9 / 15.2 · 19.7 / 39.7 |
| VIDEO 640 | slow / fast | 1.00 / 1.00 | 1.2 / 1.4 · 1.3 / 3.4 | 0.18 · 0.23 | 18.8 / 44.2 · 18.7 / 36.0 |
| VIDEO 640 | **fast + blur** | **0.69** | 1.7 / 8.3 | 0.37 | 21.4 / 43.6 |
| VIDEO 480 | fast / fast + blur | 1.00 / **0.70** | 1.3 / 4.9 · 1.6 / 9.8 | – | 20.3 / 41.1 · 20.2 / 43.8 |
| VIDEO 320 | fast / fast + blur | 0.95 / **0.65** | 1.6 / 6.1 · 1.7 / 8.3 | – | 20.4 / 38.4 · 23.7 / 45.4 |
| IMAGE 640 | slow / fast | 1.00 / 1.00 | 0.9 / 1.2 · 0.9 / 1.4 | 0.21 | 34.1 / 70.2 · 30.1 / 53.1 |
| IMAGE 640 | **fast + blur** | **0.58** | 0.8 / 7.0 | 0.37 | 30.5 / 53.8 |

Findings:

1. **Motion blur dominates.** Every configuration loses the hand in 30–42 % of fast, blurred
   frames; nothing else drops below 0.95. Exposure (light) is likely to matter more than the
   choice of tracker — consistent with the camera finding (`CAMERA_PERFORMANCE_016.md`).
2. **VIDEO mode is right for the app**: about 10 ms faster per frame than IMAGE mode, at the
   cost of a small lag in fast strokes (p95 error 3.4 vs 1.4 px at 1280 width — about 2 % of the 160 px stroke;
   the hand's palm size in the photograph was not measured).
3. **Inference width barely changes latency** (the model input size is fixed); 320 loses
   accuracy and some detection in fast strokes. Keep 640.
4. Jitter at rest is under 0.5 px even with noise: not a cause of false swipes.

The first run of this lab reported p95 errors near 270 px: a measurement bug (the photograph
has two hands, and matching to the resting position swapped them once the image moved). Fixed
by matching to the displaced truth; reported here because the first numbers were wrong.

## 4. For 016B

Measure on the annotated D016 video: detection during real flicks by unique fps and
brightness (both now recorded per frame); whether an exposure-limited camera explains the
missed first strokes; only then consider a second tracker.
