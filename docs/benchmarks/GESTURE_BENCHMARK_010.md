# Gesture benchmark - Brief 010 (0.10.0b1)

The Director approved the Brief 009 motion experience. Brief 010 protected it: the motion
engine is **unchanged**. One candidate was tested and rejected; the evidence-dependent items
(independent recall and precision, repeated gestures, real false-trigger rate) still need new
recordings.

## 1. Frozen baseline (CP 63.1)

| Item | Value |
|---|---|
| Baseline commit | `75262d9` (0.9.0b1) |
| Engine source since then | no change in `gestures/`, `motion/`, `vision/`, `actions/`, `core/pipeline.py`, `core/mailbox.py` (`git diff 75262d9`) |
| Key defaults | `STALL_SPEED` 0.4, `BOTTOM_ZONE` 0.85, `early_min_fps` 22, `down_stop_fraction` 0.5, per-direction cooldown 0.5 s, global cooldown 0.4 s, two-frame capture buffer |
| Gesture mappings | unchanged (`DEFAULT_MAPPING`): finger/hand up -> next Short, down -> previous Short, right/left -> next/previous browser tab, half-heart -> like, open palm -> pause/resume |
| Downward decision delay (Brief 009) | 192 ms finger, 367 ms whole hand (median, development recordings) |
| False events (Brief 009, development data) | 11 in 249 s (any hand shape), 6 (pointing finger only) |
| Processing latency (Brief 009 replay) | about 10 ms median capture -> recognition |

Five-configuration gate (`scripts/gesture_gate.ps1`, frozen 0.6.0b1 baselines: recorded, 20
fps, 15 fps, 10 % frame loss, pointing finger only):

| When | Result |
|---|---|
| Start of Brief 010 (75262d9) | no regression in all five (exit 0) |
| After the UI checkpoint (062e3d2) | no regression in all five (exit 0) |
| Final (after all changes) | no regression in all five (exit 0) |

All figures are on the **development recordings**, which were used to build the engine. They
are not independent evidence.

## 2. Independent dataset preparation (CP 63.2)

`scripts/record_gestures.py --holdout <ID>` writes to `recordings/holdout/`. Such a file:
* is never overwritten;
* is marked `"purpose": "held-out evaluation only; never used for tuning"`;
* carries its identifier.

Five identifiers are prepared, H010-01 to H010-05:
* both hands, finger and fist swipes;
* rapid repeated and alternating swipes;
* half-heart and open palm with separate calibration and evaluation parts;
* 10 minutes of ordinary activity.

The commands are in `docs/milestones/BRIEF_010_VALIDATION.md`. **No held-out recording exists
yet** (no person was available); the existing recordings stay development data.

## 3. False positives (CP 63.3)

Nothing new to learn from the same 4 minutes of development negatives (the Brief 009 analysis
stands: the 11 events are spread over fist repositioning, lowering out of view, natural
movement, opening and closing the hand, rest and poses). No threshold was raised; no
classifier was trained (training and evaluation would overlap). **Not changed.**

## 4. Repeated and fast gestures (CP 63.4)

No rapid-repeat recording exists (H010-03 prepares one). Recognition and executed actions are
measured separately by the tools (`evaluate_gestures.py` repeat labels; dispatcher outcomes).
**Not measured; not changed.**

## 5. Low frame rate (CP 63.5)

At 15 fps (frame-dropped development recordings) the wrong-direction events are:

| Row | Wrong direction | Where |
|---|---|---|
| finger down | 3 | the 2026-11-26 recording, "swipe down ×4" produced 3 *up* events |
| finger up | 3 | same recording, "swipe up ×4" produced 3 *down* events |
| fist down | 3 | session-5 fist rows: *up* events |

**Candidate (rejected): partial-stroke return suppression.** Below 22 fps, a stroke that
reversed after at least a fraction of the swipe distance at swipe speed was remembered, so its
return would be suppressed.

| Fraction | Gate | Wrong direction at 15 fps |
|---|---|---|
| 0.4 | one finger reversal lost (3/4) | 3 / 3 / 3 (unchanged) |
| 0.5 | **regression**: finger reversal down | - |
| 0.6, 0.75 | no regression | 3 / 3 / 3 (unchanged) |

The candidate had no effect on the target errors. So the outward strokes are not being
recognised and then reversed: at 15 fps they are apparently never started as strokes (too
few frames above the start speed), and only the slower return qualifies. Suppressing them
would need per-frame analysis of these segments and fresh low-fps recordings. The code was
reverted (the engine stays frozen). **Unresolved.** The duplicate-hand filter and the
>= 22 fps downward rule are unchanged.

## 6. Driver timestamps (CP 63.6)

`scripts/probe_driver_timestamps.py` on the real webcam (1280 × 720 requested at 30 fps, 60 s
per backend, 2026-11-29):

| | Media Foundation (default) | DirectShow |
|---|---|---|
| Delivered | 30.04 fps | 29.99 fps |
| Driver times available | 98.4 % of frames (the rest equal to arrival after mapping; 0 invalid) | none (`POS_MSEC` unsupported) |
| Arrival interval (mean / SD / p99 / max) | 33.3 / **11.7** / 67.2 / 79.7 ms | 33.3 / 4.8 / 50.2 / 52.6 ms |
| Driver interval (mean / SD / p99 / max) | 33.3 / **1.0** / 33.3 / 33.3 ms | - |
| Driver discontinuities | 0 | - |
| Arrival after driver time (median / p95 / max) | 13 / 43 / 62 ms | - |
| Bursts (two frames < 5 ms apart) | 107 in 60 s | 0 |

The driver times are reliable: regular, no discontinuities, no invalid values. Media
Foundation's arrival times are bursty, so speeds from arrival times are noisy. DirectShow
arrives more evenly but has no driver times.

Recognition still uses arrival times: the only evidence on recognition (Brief 009 candidate
H, on a periodic approximation) regressed, and no recording with both clocks and labels
exists. The H010 recordings save both clocks, which allows a proper comparison.
**Investigated; not adopted.**

## 7. Frame buffer (CP 63.7)

The two-frame bounded buffer is unchanged. Endurance run A (real camera, 60 min, live
preview, `PERFORMANCE_010.md`):
* **frames dropped:** 0;
* **latency:** capture to result 10.3 ms median, 11.0 ms p95, 11.2 ms p99, 11.7 ms max;
* **queues:** no unbounded queue exists (the buffer holds at most two frames).

## 8. Camera (CP 63.8)

* **Development webcam:** limited to 1280 × 720 at 30 fps (Brief 009); no high-frame-rate
  requests were repeated.
* **Settings, Camera:** shows the requested frame rate and the measured rate while running;
  the console's Camera tab shows requested and delivered resolution and fps.
* **No high-fps claim:** recognition above 30 fps has not been physically validated.
