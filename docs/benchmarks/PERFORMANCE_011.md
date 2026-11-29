# Performance 011

Machine: the development computer (Windows 11, 16 GB), the same one as Briefs 007-010. Reports (local): `reports/b11_modes.{json,txt}`, `reports/b11_heatmap.json`,
`reports/b11_gaze_endurance.json`.

## Full application, identical input (`scripts/benchmark_modes.py --seconds 45`)

The real application with a replayed hand recording (1,351 frames, the real hand model on
every frame). Gaze scenarios: the real face worker and gaze engine run, but the synthetic
camera image holds no detectable face, so the engine's output is replaced by scripted
positions on the Short (fixations of 0.8 s). Mapping, trail, heatmaps and painting are the
real code. A friend's positions arrive at 10 per second in the Together scenarios.

| Scenario | Capture -> recognition median / p99 (ms) | UI lateness max (ms) | App CPU (% of machine) | Dropped | Gaze layer paint median / p95 (ms) |
|---|---|---|---|---|---|
| Studio | 10.4 / 19.3 | 268 (one start-up stall) | 2.39 | 0 | - |
| Studio, repeated | 10.4 / 18.9 | 21 | 2.51 | 0 | - |
| Studio + live preview | 10.4 / 19.6 | 12 | 2.92 | 0 | - |
| Broadcast basic | 10.2 / 18.6 | 94 | 2.60 | 0 | - |
| Broadcast skeleton + trails | 10.2 / 18.3 | 8 | 2.46 | 0 | - |
| Broadcast transparent | 10.3 / 18.6 | 308 | 3.97 | 0 | - |
| Broadcast clown | 10.2 / 18.5 | 6 | 2.75 | 0 | - |
| Broadcast eye overlay | 10.3 / 19.6 | 8 | 3.17 | 0 | - |
| Broadcast, everything | 10.1 / 18.1 | 8 | 3.78 | 0 | - |
| Background | 9.8 / 17.0 | 59 | 1.91 | 0 | - |
| **Studio + preview + gaze point** | 10.1 / 17.8 | 25 | 3.16 | 0 | 0.18 / 0.24 |
| **+ gaze trail** | 10.1 / 17.9 | 7 | 3.39 | 0 | 0.79 / 1.15 |
| **+ point and heatmap** | 10.2 / 18.2 | 12 | 3.40 | 0 | 0.74 / 1.08 |
| **+ Together, friend's gaze, combined heatmap** | 10.2 / 18.0 | 9 | 3.51 | 0 | 1.29 / 1.82 |
| **Broadcast everything + gaze + friend** | 10.1 / 18.5 | 9 | 4.29 | 0 | - (Broadcast hides the Short) |

* The same 12 gestures were recognized in the same order in all 15 scenarios: the gaze
  features do not change recognition.
* Gaze adds about 0.25-0.6 percentage points of CPU over Studio + live preview (mostly the
  face model, which runs only while a gaze feature is on) and nothing measurable to
  recognition latency.
* The single large UI lateness values (268 ms, 308 ms, 94 ms) are one-off events at
  scenario start (window creation, model loading) in scenarios without gaze; p99 lateness
  stayed at or below 6.4 ms everywhere.
* Memory: all scenarios ran in one process one after another, so the resident memory column
  of the report grows across scenarios and is not per scenario. Bounded memory for gaze is
  shown by the endurance run below.

## Gaze components (`scripts/benchmark_heatmap.py`)

| Step | Median | p95 |
|---|---|---|
| Gaze engine per face result (features + physical-ray estimate + fixation filter) | 0.069 ms | 0.091 ms |
| Heatmap add (27 x 48 grid) | 0.013 ms | 0.015 ms |
| Combined heatmap | 0.013 ms | 0.014 ms |
| Heat colours, vectorized (was per cell: 0.65 ms) | 0.078 ms | 0.083 ms |
| Heat image rebuild | 0.085 ms | 0.095 ms |
| Layer paint, Short at 470 x 836, point / trail / heatmap / combined | 0.32 / 0.58 / 0.64 / 0.77 ms | up to 1.15 ms |
| Layer paint, Short at 1080 x 1920 (worst case: new heat image every paint) | 0.32 / 0.61 / 1.10 / 1.27 ms | up to 2.66 ms |

Calibration fitting (9 dots, 24 observations each + sweep): 26 ms; accuracy evaluation: 15 ms
(both on the UI thread once at the end of the run).

## Gaze endurance (`scripts/gaze_endurance.py --minutes 20`)

Automated, synthetic (simulated face behind the real face worker; no person). Calibration,
accuracy check and recalibration, 59 view changes, 19 theme changes, 29 Short changes,
7 heatmap-mode changes, a friend sharing at the 10 per second limit with one disconnect and
reconnect, hand and segmentation models running.

| Measurement | Result |
|---|---|
| Measured | 1,195.5 s |
| Resident memory | 290.3 MB first quarter, 290.9 MB last quarter, max 301.8 MB; slope after 2 min **+0.05 MB/min** |
| Bounded structures | trails <= 120 points, heatmap grids fixed, paint timing window <= 120, host rate window <= 20: **all bounded** |
| App CPU | 3.3 % of the machine (median) |
| UI lateness | p50 0.05 ms, p99 4.9 ms, max 136 ms |
| UI stalls (> 150 ms) | 2: start-up (322 ms) and one of 175 ms while the clown nose was drawn after a view change |
| Gaze observations | 17,837 |
| Friend's positions | 9,148 accepted; 353 dropped as "another Short" (the 1.5 s grace after each Short change); none for rate, age or validity |
| Synthetic accuracy check | 42 px fixation median, 35 px on the Short grid ("good"), simulated face, not a person |

## Not measured here

* Real-camera long sessions B-F of Brief 010 (see `docs/milestones/BRIEF_011_REPORT.md`,
  Brief 010 endurance status): the resumable queue `scripts/endurance_011.ps1` is ready; the
  runs need the Director's authorization.
* The gaze engine on a real face over a long session (the face model on a real face costs
  the same as on any face; the engine's 0.07 ms is measured on simulated observations).
