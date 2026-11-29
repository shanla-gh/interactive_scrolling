# Performance and long-session reliability - Brief 010 (0.10.0b1)

Development machine: Windows 11 Pro 26200, Intel 14 cores / 20 threads, 15.6 GB RAM,
Python 3.12.10, PySide6 6.10.3, MediaPipe 1.2.3. Distributions are median / p95 / p99 / max.

## 1. Full-application replay, before and after (CP 60.4)

`scripts/benchmark_modes.py --seconds 45` replays the same development recording through the
real window in every presentation mode (method: PERFORMANCE_009.md). Brief 009 is
`reports/b9_modes_after.json` (0.9.0b1); Brief 010 is `reports/b10_modes_after45.json`, run on
a quiet machine.

| Scenario | Capture -> recognition median (ms) 009 -> 010 | p99 | UI lateness max (ms) | App CPU mean (%) | Overlay paints | Dropped |
|---|---|---|---|---|---|---|
| Studio | 10.6 -> 10.2 | 21.6 -> 17.7 | 27.8 -> 4.8 | 3.15 -> 2.45 | - | 2 -> 0 |
| Studio, repeated | - -> 10.3 | - -> 17.8 | - -> 27.2 | - -> 2.52 | - | - -> 0 |
| Studio + live preview | 10.7 -> 10.3 | 19.8 -> 18.2 | 114.0 -> 14.0 | 3.85 -> 3.08 | - | 0 -> 0 |
| Broadcast basic | 10.4 -> 10.2 | 19.8 -> 17.6 | 20.3 -> 7.5 | 2.55 -> 2.77 | 1,751 -> 1,760 | 0 -> 0 |
| Broadcast skeleton + trails | 10.2 -> 10.0 | 17.6 -> 17.3 | 9.4 -> 7.0 | 2.68 -> 2.50 | 1,758 -> 1,753 | 0 -> 0 |
| Broadcast transparent | 10.0 -> 9.9 | 18.6 -> 17.3 | 10.5 -> 13.3 | 3.78 -> 3.50 | 1,727 -> 1,736 | 0 -> 0 |
| Broadcast clown | 10.2 -> 10.2 | 18.7 -> 17.6 | 8.0 -> 7.3 | 3.06 -> 2.86 | 1,756 -> 1,754 | 0 -> 0 |
| Broadcast eye overlay | 10.2 -> 10.5 | 18.6 -> 21.9 | 6.2 -> 12.8 | 2.73 -> 3.11 | 1,748 -> 1,738 | 0 -> 0 |
| Broadcast, everything | 10.0 -> 10.0 | 18.2 -> 18.0 | 8.3 -> 7.9 | 4.44 -> 4.20 | 1,746 -> 1,734 | 0 -> 0 |
| Background | 10.5 -> 10.5 | 18.0 -> 17.9 | 14.6 -> 27.2 | 2.25 -> 2.22 | - | 0 -> 0 |

**Results:**
* **Gestures:** the 12 recognized gestures are identical in all 10 scenarios.
* **Latency:** recognition latency is unchanged (about 10 ms median).
* **CPU in Studio:** lower (3.15 -> 2.45 %; 3.85 -> 3.08 % with the preview), because the
  console's detail panels no longer update while hidden.
* **Overlay:** paints stay at the camera rate (no repaint loop).
* **Other changes:** the remaining differences are within run-to-run noise. The eye-overlay
  p99 (+3 ms) and the Background UI maximum (27 ms) are single values.

An earlier 75 s run (`reports/b10_modes_after.json`) is **not** used: the 15 fps gate
experiments ran at the same time.

## 2. Visual changes (CP 60.4)

| Change | Measurement | Verdict |
|---|---|---|
| Theme switch, application-wide stylesheet | 373–386 ms per switch | rejected (UI stall) |
| Theme switch, per-window styling | 28–33 ms call, 37–48 ms with events; first switch 201 ms; Settings ~100 ms in its own turn | adopted |
| Window start-up | first show of the main window 256–286 ms (polish and layout of ~390 widgets; logged as a start-up stall) | one-time, before use |
| Panel collapse / expand, Focus view | immediate (no animation); `setSizes` only | adopted (no animation by design) |
| Preview paint | 0.90 ms mean, 4.3 ms max (60 min, run A) | fine |
| Camera view paint | 0.59 ms mean, 7.8 ms max (run A) | fine |
| Gesture feedback fade | bounded 40 ms timer (Brief 009) | unchanged |

## 3. Long-session stall investigation (M64)

### Instrumentation added (CP 64.2)

* **Watchdog self-lateness** (`Stall.watchdog_late_ms`): if the watchdog thread's own 10 ms
  waits are late during a stall, the whole process paused, not only the UI thread.
* **Independent machine pause probe** (`scripts/pause_probe.py`): a separate interpreter that
  records any wake-up more than 50 ms late, with wall-clock time. Each stall is matched
  against it (`machine_pause_ms`).
* **Context per stall:** wall-clock time, the section, the UI stack, GC time, worker gaps and
  the last Qt event. Preview paint time is a section of its own.
* **Run options:**
  * `--steady`: ordinary use, with no camera restarts, resizes or option toggles;
  * `--stay-awake`: the process keeps the computer awake; no power setting is changed;
  * `--eye-overlay`.
* **Queue:** `scripts/endurance_010.ps1` runs the six scenarios in order.

### Runs

| Scenario (CP 64.1) | Duration | Status |
|---|---|---|
| A: Studio + live preview, browser automation detached, steady | **60 min** | **completed** |
| B: Studio + live preview, automation connections kept (like Brief 009) | 45 min planned | **not run**: stopped about 2 minutes after start (no data). Claude Code stopped the background run queue because the computer was critically low on memory. What used the memory at that moment was not recorded; the next morning 3.1 of 16 GB were free, with a snapshot tool using 2 GB and Edge several hundred MB per process. Not restarted without the Director's approval |
| C: Studio without a browser | 45 min planned | not run (same queue) |
| D: Broadcast with all optional models, transparent | 45 min planned | not run |
| E: Background Mode | 30 min planned | not run |
| F: live preview + eye tracking | 45 min planned | not run |

### Run A (real webcam, live preview of real YouTube Shorts, 60 min)

| Measurement | Result |
|---|---|
| Measured | 3,600.6 s |
| Camera / processing / display rate | 30.1 / 30.1 / 30.1 fps mean (min 28.5) |
| Capture -> result latency | 10.3 / 11.0 / 11.2 / 11.7 ms |
| Hand inference | 9.8 / 10.1 / 10.3 / 11.3 ms |
| Frames dropped | **0** |
| Preview | 105,793 frames received, 105,780 decoded, 29.5 fps at the end, transport 4.6 ms median, 0 skipped |
| UI heartbeat lateness | 0.0 / 1.4 / 2.2 / 135 ms (72,008 beats) |
| UI stalls (> 150 ms) | **3**: two at start-up (367 ms first window show, 207 ms first tray update) and one at shutdown (474 ms, harness teardown at 3,600.5 s). **None during the 60 minutes** |
| Machine pauses (probe) | 0 |
| CPU (app, share of machine) | 4.0 % mean, 9.1 % max |
| Memory (resident) | first minute 395 MB, last minute 362 MB; max 402 MB: **no growth** |
| Threads | 118–128 |
| Worker threads alive after close | none; shutdown 0.32 s |

Compared with Brief 009 (`b9_endurance_normal_preview30.json`, 30 min, browser automation
connected, periodic camera restarts and resizes):

| | Brief 009 | Run A |
|---|---|---|
| Mid-run UI stalls | 16 (215–1,127 ms, after minute 15) | 0 in 60 min |
| Worst heartbeat lateness | 1,109 ms | 135 ms |
| Dropped frames | 810 (before the two-frame buffer) | 0 |

### Classification (CP 64.5)

* **Run A:** an ordinary 60-minute session with the live preview showed **no** stalls; the
  machine probe saw no pauses.
* **Probable explanation of the Brief 009 stalls:** the test harness. Run A and the Brief 009
  run differ in two ways, the attached DevTools connections and the periodic restarts and
  resizes, so this is **not confirmed**. Scenario B (the Brief 009 conditions) would separate
  the two causes; it did not run.
* **Brief 009 attribution:** in Brief 009 the capture and processing threads paused together
  with the UI (for example 873 ms at minute 15.8). That points to a process-wide pause (the
  GIL held, or the process suspended), not to slow UI work.
* **Classification:** an unreproduced failure with a probable explanation, **not a resolved
  defect**. Broadcast, Background and eye-tracking endurance with the new instrumentation is
  pending.
* **Other start-up and shutdown stalls:**
  * the 2,054 ms stall in the real-preview screenshot run comes from that script starting
    Edge and DevTools on the UI thread (harness);
  * the first-show stall at start-up is a one-time cost.

### Optimizations made (CP 64.3)

* **Hidden widgets:** console detail panels (tracking, motion, recognition, performance,
  camera, eye) refresh only while visible.
* **Themes:** applied per window; hidden windows restyle when next shown.
* **Animation:** the cinema layout does not animate panels.

## 4. Browser reliability (CP 64.4)

| Test | Result |
|---|---|
| Browser fixture suite, 10 consecutive runs | 210 / 210 passed |
| `test_tab_navigation_leaves_and_returns_to_shorts` alone, 10 runs | 10 / 10 |
| Real YouTube end to end, before the fix | 25 / 32 (three batches: 9/10, 8/10, 8/12) |
| Root cause | the first navigation after the Shorts page loaded was ignored by YouTube while the first Short's playback had not advanced: 4 of 5 attempts at `currentTime` 0 failed, 0 of 7 once playback had run 0.2 s (page state logged before every action) |
| Fix | extension 0.5.1 waits, bounded at 1 s and only before the first navigation after a page load, for playback to advance or the video to be paused; no retry, so no double navigation |
| Real YouTube end to end, after the fix | **20 / 20**; first navigation 210–837 ms |
| Real-preview capture (`capture_live_preview.py`) | received 30.0 fps, painted 29.8 fps, decode 1.3 ms median, Next Short from the app succeeded |

## 5. Packaging

`scripts\build.ps1` -> `dist\InteractiveScrolling-0.10.0b1-windows-x64.zip` (157.6 MB). The
`--self-test` ran on a copy in a new temporary folder with an empty data folder: **PASS**
* the three models were verified;
* hand, segmentation and face inference ran;
* settings and the statistics database were created.

Unsigned; same machine only.
