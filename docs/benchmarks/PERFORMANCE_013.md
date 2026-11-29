# Performance — Brief 013 (0.13.0b1)

This computer (Windows 11, the development laptop), about 4.4 GB of RAM free and the C: drive
at 96 % before the measurements. Heavy outputs were written to E:.

## 1. Motion regression gate (frozen 0.6.0b1 baselines)

`scripts\gesture_gate.ps1`, exit 0 (`reports/b13/gate.log`):

| Configuration | Result | Ordinary-activity events | Confirmation median |
|---|---|---|---|
| recorded frame rate | no regression | 11 → 11 | 0.258 → 0.258 s |
| 20 fps (synthetic) | no regression | 13 → 13 | 0.273 → 0.273 s |
| 15 fps (synthetic) | no regression | 10 → 10 | 0.274 → 0.274 s |
| 10 % frame loss (synthetic) | no regression | 11 → 11 | 0.273 → 0.273 s |
| pointing finger only | no regression | 6 → 6 | – |

## 2. Full application, combined workloads

`scripts/benchmark_modes.py --seconds 45`: the real application with a replayed hand
recording (1,351 frames). The real hand model runs on every frame, and the browser is scripted
(every action confirmed after 150 ms). It is a replay of development recordings, not a human
interaction test (`reports/b13/modes.json`). The same 12 gestures were recognised in every
scenario.

| Scenario | Processed / dropped | Capture → recognition median / p95 / p99 / max (ms) | UI lateness p99 / max (ms) | App CPU (% of machine) | RSS (MB) | Webcam media in |
|---|---|---|---|---|---|---|
| Normal (Studio solo window) | 1350 / 1 | 10.18 / 14.28 / 17.2 / 109.2 | 3.2 / 83 | 2.52 | 258 | – |
| + live preview | 1351 / 0 | 10.09 / 13.60 / 17.5 / 20.2 | 4.5 / 176 | 3.04 | 285 | – |
| Broadcast, everything on | 1351 / 0 | 9.78 / 13.83 / 17.5 / 23.2 | 5.5 / 10 | 4.10 | 361 | – |
| Background | 1351 / 0 | 10.28 / 14.09 / 17.3 / 19.5 | 2.8 / 48 | 2.28 | 388 | – |
| Gaze point + heatmap | **1345 / 6** | 10.07 / 13.66 / 18.1 / **273** | 5.3 / **507** | 3.46 | 360 | – |
| Gaze + Together + combined heatmap | 1351 / 0 | 10.12 / 13.49 / 18.0 / 21.6 | 5.6 / 10 | 3.63 | 445 | – |
| **Doomscroll Studio, both cameras (TLS, 24 fps)** | 1351 / 0 | 10.08 / 12.78 / 17.7 / 20.6 | 4.6 / 72 | 3.44 | 412 | **24.1 / s**; 1,061 sent, 1,115 received; encode 0.86 ms, decode 0.14 ms; 0 unsent |
| **Studio, cameras + gaze + friend's gaze** | 1351 / 0 | 10.07 / 13.23 / 17.8 / 21.1 | 6.6 / 16 | 3.86 | 441 | **24.2 / s**; 1,005 sent, 1,043 received |

Compared with Brief 012 (PERFORMANCE_012), the Studio workload with both cameras went from
8.4 to 24.1 frames per second received. App CPU went from 3.25 % to 3.44 %, and
capture-to-recognition latency is unchanged (median 10.2 → 10.1 ms).

**Recognition and action latency (all scenarios):** engine decision delay after the stroke
qualified, median 459 ms and p95 607 ms (12 gestures of this replay recording). Dispatch to
verified result: 150.5–152.9 ms, which is the scripted 150 ms browser plus about 1 ms. **The
CP 96.4 aim (p95 below 200 ms after a discernible stroke) is not met.** The engine
deliberately waits after a stroke qualifies to tell a stroke from a return or reversal. Brief
009 measured 192–367 ms medians for this wait on its data. The wait is unchanged in Brief 013
(the gate's confirmation medians are identical).

**Stalls:** the gaze point + heatmap scenario had one stall: 6 frames dropped, the
capture-to-recognition maximum at 273 ms, and UI lateness at 507 ms. Normal had one frame
dropped (109 ms) and the live preview a 176 ms UI maximum. See section 3.

Memory growth: not measured over long periods. The B–F endurance runs remain unauthorised.

## 3. Stall investigation

* **Re-run** of the three scenarios that showed stalls (`reports/b13/modes_rerun.json`). All
  clean: gaze point + heatmap 0 dropped, maximum 18.8 ms, UI maximum 7.9 ms; live preview 0
  dropped, 19.6 / 11.0 ms; normal 0 dropped, 19.3 / 5.3 ms.
* The benchmark now records the app's own stall attribution, with each stall's time relative to
  the replay (`reports/b13/modes_stalls.json`, two more scenarios). Every stall it caught was
  **outside the measured replay**:
  * at −4.8 s, 234–297 ms in `theme._ShowFilter.eventFilter`: the window is styled the moment
    it is first shown (startup);
  * at +46 s, 331–463 ms in a thread join, with the camera and processing threads paused too:
    shutdown.
* **Unresolved:** the first run's stall *inside* the gaze + heatmap replay (507 ms UI, 6
  frames) did not reproduce in two re-runs, and that run had no attribution yet. Brief 012
  recorded one similar stall (114 ms) in the same scenario. It is reported as an intermittent,
  unattributed stall. A longer run with attribution is needed (part of the unauthorised B–F
  schedule).
* **Harness fix:** the "opening handshake failed" log in the first Studio run came from the
  benchmark's own friend thread, which could still reconnect while the Host's media server
  shut down. The thread is now joined first, and the log is gone (`modes_studio_rerun.log`). A
  stand-alone reproduction of app-style reconciling connected 5 of 5 times with no error log.
  The app reconciles media on the UI thread only.

## 4. Webcam media (two processes, loopback)

See `docs/architecture/MEDIA_TRANSPORT.md` (Brief 013 section): 23.75–24.2 fps each way over
TLS 1.3, frame age p95 2.9–3.4 ms, 470 kbit/s, CPU 0.40–0.45 % per process.

## 5. Shared Feed player (prototype)

`docs/architecture/SHARED_FEED.md`: with the WebEngine processes, 555–768 MB while a Short
plays, and 0.5–3.7 % CPU of the machine. Not part of the package.
