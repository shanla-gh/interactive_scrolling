# Performance: Brief 015 (0.15.0b1)

This computer. C: has 22 GB free (96 % full); heavy outputs went to E: (806 GB free). Raw
outputs are in `reports/b15/` (local, never committed).

## 1. Frozen engine regression

* `scripts\gesture_gate.ps1` on the four historical recordings, all five configurations
  (recorded rate, 20 fps, 15 fps, 10 % frame loss, finger only), **run five times**: no
  regression in any run, and the output was byte-identical across runs.
* The hand-tracking, motion, gesture and gaze code is unchanged since Brief 014:
  `git diff dc184b6` shows no change in `gestures/`, `motion/`, `gaze/` or `vision/`.
  `config/settings.py` only gained the research-recording settings section.
* No recognition figure in this brief is a Computer Vision Evolution result.

## 2. Full application, combined workloads

Replay of a real hand recording through the real window (`scripts/benchmark_modes.py`,
45 s per scenario, browser scripted at 150 ms; `reports/b15/modes*.json`):

| Scenario | Processed / of | Capture → recognition median / p95 / p99 / max (ms) | UI lateness p99 (ms) | App CPU | Gestures |
|---|---|---|---|---|---|
| Normal | 1350 / 1351 | 10.1 / 14.5 / 18.2 / 126.8 | 3.3 | 2.3 % | 12 |
| Normal + live preview | 1351 / 1351 | 10.0 / 13.5 / 17.1 / 18.9 | 4.4 | 2.8 % | 12 |
| Gaze point + heatmap | 1351 / 1351 | 10.0 / 13.4 / 17.6 / 87.8 | 4.9 | 3.6 % | 12 |
| Broadcast, every layer | 1351 / 1351 | 9.8 / 13.6 / 16.9 / 18.5 | 5.4 | 4.0 % | 12 |
| Studio: both cameras, gaze, encrypted session | 1350 / 1351 | 10.0 / 13.4 / 18.2 / 56.8 | 6.4 | 3.9 % | 12 |
| **Normal + preview + voice call** (two voice peers streaming at the same time) | 1351 / 1351 | 10.5 / 13.2 / 17.9 / 22.1 | 4.1 | 2.9 % (app) + 0.7 % (voice) | 12 |
| **Normal + preview + research recording** (raw frames to MJPG) | 1349 / 1351 | 10.0 / 14.1 / 17.7 / 129.8 | 4.3 | 3.8 % | 12 |

* The recognized gesture sequence is identical in every scenario.
* The Brief 014 figures (about 10 ms median, 13–15 ms p95) are unchanged.
* **Voice** adds about 0.4 ms to the median and nothing to p95. During the benchmark it
  ran at 50.8 packets/s with 0 loss and a 30 ms jitter buffer, at 0.7 % of the machine and
  650 MB across the WebView2 processes of both peers. One peer is about half of that.
* **Research recording** wrote 1349 frames, dropped 0, at 29.97 fps. Recognition latency
  was unchanged, and CPU rose by about 1 % of the machine. The benchmark's camera image is
  synthetic and compresses much better than a real face (22 MB for 45 s, against
  286 MB/min measured for real webcam frames), so the encoding cost of real frames is
  higher than this. That is not measured, because recording a person is not part of this
  brief.
* The isolated maxima (127 ms and 130 ms) are single frames, one in a scenario without any
  Brief 015 feature active. They are of the kind Brief 014 attributed to scheduling. p99
  stays under 19 ms everywhere.

## 3. Voice (synthetic, one computer)

From `scripts/voice_probe_015.py` (`VOICE_ARCHITECTURE_015.md` has the full table):

* connection set-up 0.02–0.25 s on loopback;
* 44.8 kbit/s per direction;
* 30 ms jitter buffer;
* revocation stops capture in under 1 ms (track ended), with silence at the friend in
  0.36 s.

Mouth-to-ear latency and network behaviour need two computers.

## 4. Camera (`CAMERA_COMPATIBILITY_015.md`)

The laptop webcam delivers 30 unique fps at most. 60 fps and 1080p requests are not
honoured. The host arrival interval is 32 ms median and 48 ms p95, against a driver
interval of 33.3 ms. Real frames at research quality need 253–286 MB per minute.

## 5. Video quality (`VIDEO_QUALITY_015.md`, M118)

The live preview frames now match the painted size (474×842 for a 474×842 area), instead of
being upscaled from 354×630.

## 6. UI (`UI_DESIGN_SYSTEM_015.md`)

| Operation | Time |
|---|---|
| window construction / first paint | 552 / 91 ms |
| theme switch (median) | 183 ms (the slowest UI action; a whole-app restyle) |
| Diagnostics open / close | 16 / 10 ms |
| resize (median / max) | 14 / 66 ms |
| Settings search (median / first) | 11 / 125 ms |

No UI stall was recorded while these ran. Frame processing slowed from 51 to 45 frames/s
while the UI operations ran back to back.

## 7. Not measured

* Two computers (voice latency, echo, Wi-Fi, firewall).
* Real-frame encoding cost of research recording.
* Long-run memory growth: the multi-hour B–F endurance runs remain unauthorised and were
  not started.
* Low-end hardware.
* The packaged build under load: only its self-test was run (see the validation report).
