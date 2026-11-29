# Performance 012 (Brief 012, Milestone 90)

Machine: the development computer (Windows 11, 16 GB), the same one as Briefs 007–011. Reports
(local): `reports/b12/modes.{json,txt}`, `reports/b12/studio_media.json`,
`reports/b12/research_final.json`.

## Motion engine protection (CP 90.1)

`scripts/gesture_gate.ps1` against the frozen 0.6.0b1 baselines. These are the Director's
development recordings, replayed.

| Configuration | Result | Ordinary-activity events | Confirmation median |
|---|---|---|---|
| recorded frame rate | no regression | 11 → 11 | 0.258 → 0.258 s |
| 20 fps | no regression | 13 → 13 | 0.273 → 0.273 s |
| 15 fps | no regression | 10 → 10 | 0.274 → 0.274 s |
| 10 % frame loss | no regression | 11 → 11 | 0.273 → 0.273 s |
| pointing finger only | no regression | 6 → 6 | – |

- **Swipe recognition** is unchanged.
- **The open palm** may now drift 0.35 palms. No new false events appeared in the negative segments; ordinary-activity events are unchanged.
- **Open-palm recall on the old recordings** stays 0 / 3. In those segments the hand is mostly classified as "other" or "fist", not as an open palm (tracking, not the stillness rule). The Director's live palm attempts are summarized in PLAYBACK_CONTROL.md.

## Combined workloads (CP 90.2)

The real application with a replayed hand recording (1,351 frames, the real hand model on every frame), 45 s per scenario, `scripts/benchmark_modes.py`.
- **Gaze scenarios** run the real face worker and gaze engine. Because the camera image holds no detectable face, the positions are scripted.
- **Studio scenarios:** a friend on this computer joins over loopback, Doomscroll Studio opens, and both share their camera. The host shares its real frames; the friend shares a synthetic picture.

| Scenario | Capture → recognition median / p95 / p99 (ms) | UI lateness p99 / max (ms) | App CPU (% of machine) | Dropped | Gaze layer paint median / p95 (ms) | Camera media in / out |
|---|---|---|---|---|---|---|
| Studio (solo window) | 10.25 / 13.75 / 17.7 | 3.1 / 6 | 2.39 | 0 | – | – |
| + live preview | 10.20 / 13.34 / 17.7 | 4.3 / 45 | 2.90 | 0 | – | – |
| + gaze point | 10.17 / 12.92 / 17.2 | 4.6 / 9 | 3.42 | 0 | 0.16 / 0.24 | – |
| + point and heatmap | 10.28 / 13.66 / 17.6 | 5.8 / 114 (one stall) | 3.54 | 0 | 0.58 / 1.13 | – |
| + Together, friend's gaze, combined heatmap | 10.32 / 14.90 / 18.5 | 6.2 / 14 | 3.83 | 0 | 1.11 / 1.95 | – |
| Broadcast everything + gaze + friend | 10.47 / 14.76 / 20.0 | 5.7 / 17 | 4.21 | 0 | – (Short hidden) | – |
| Background | 10.22 / 13.93 / 17.5 | 2.5 / 31 | 2.16 | 0 | – | – |
| **Doomscroll Studio, both cameras shared** | 10.18 / 12.89 / 17.7 | 4.4 / 10 | 3.25 | 0 | – | 8.4 / s in; 360 sent; encode 0.88 ms, decode 0.14 ms |
| **Doomscroll Studio, cameras + gaze + friend's gaze** | 10.10 / 13.17 / 17.7 | 6.3 / 14 | 3.85 | 0 | 1.06 / 1.63 | 8.2 / s in; 358 sent |

- **Recognition is unaffected.** The same 12 gestures were recognized in the same order in all nine scenarios, and the capture → recognition times are within 0.4 ms of the solo window.
- **Camera sharing costs** about 0.35 percentage points of CPU over Studio + live preview (3.25 vs 2.90 %). That covers encoding the host's frame at 10 / s on the UI thread and decoding the friend's.
- **Memory:** all scenarios run one after another in one process, so the resident memory (254 → 531 MB) accumulates loaded models and windows across scenarios. It is not a per-scenario cost.
- **Compared with Brief 011** (same benchmark, 45 s): Studio 10.4 / 19.3 ms and 2.39 % CPU then, 10.25 / 17.7 ms and 2.39 % now. Engine 2.0 adds nothing measurable to recognition.
- **Single stall:** the one 114 ms UI stall (point and heatmap) occurred once; p99 stayed at 5.8 ms.

## Gaze engine cost

| Estimator | Per observation (median, one call) |
|---|---|
| Brief 011 physical ray | 23–33 µs |
| Engine 2.0 (per-axis ridge + range check) | 46–97 µs |

Calibration fit: 19–22 ms (leave-one-dot-out selection over the candidate inputs). Both happen at most 15 times per second, on the UI thread.

## Webcam media (two processes, loopback)

See MEDIA_TRANSPORT.md:
- 8.6 frames per second each way;
- frame age 0.8 ms median / 2.1 ms p95;
- encode 0.33 ms, decode 0.22 ms;
- 167 kbit/s with synthetic pictures (real pictures about 0.4–1.4 Mbit/s);
- 0.17 % CPU per process.

## Browser reliability (CP 90.3)

| Run set | Passed | Failures |
|---|---|---|
| Brief 011 | 18 / 21 | 3 × page hidden mid-action |
| Brief 012, before the change | 8 / 10 | 1 × YouTube never loaded the video (no command sent, 45 s); 1 × page hidden mid-action, same URL, no focus |
| Brief 012, occlusion tracking off for the off-screen test browser | **12 / 12** | none; the page was never hidden |

**Comparison of the two explanations:**
- **Browser focus:** the test window is never focused (`focused:false` in every run, also in passing ones).
- **Extension context and dispatch:** unchanged between passing and failing runs.
- **Page state:** "visible" before the command, "hidden" during it, with the same URL.
- **Conclusion:** this is Chromium hiding an occluded, off-screen window, not Edge switching tabs (the Brief 011 explanation) and not an app defect.
- Pause and resume on the real site succeeded in every completed run, about 15 ms each.

## Long sessions (CP 90.4)

- Run A is complete (Brief 010).
- B–F are not run: the brief does not authorize them, and no authorization was given.
- Pre-checks done:
  - free space: C: 21.7 GB, E: 807 GB;
  - no `Cr24` package leftovers;
  - Edge processes from the tests ended;
  - throw-away folders listed (below).

## Storage and memory (CP 90.5)

- **Leftovers:** 219 `is-*` folders (372 MB) from earlier benchmark, screenshot, stability and self-test runs, most of them empty. Not deleted; that needs the Director's approval.
- **New scripts** create such folders through `scripts/_tempdir.scratch()`, which removes them at exit.
- **Test browsers** keep their temporary files in their profile (Brief 011 fix; 0 leftovers).
- **Disk:** packages are built on E:.
- **Models:** none were downloaded in this brief.

## Distribution (CP 90.6)

- `dist\InteractiveScrolling-0.12.0b1-windows-x64.zip` builds.
- `--self-test` with an empty data folder: **PASS** (three models verified; hand, segmentation and face inference ok; settings and statistics created).
- No new runtime dependency: Studio media uses `websockets` and OpenCV, which the package already ships.
- Unsigned; clean machine untested.
