# Performance — Brief 014 (0.14.0b1)

This computer. C: had 22 GB free (96 % full), checked before builds and long runs; heavy
outputs went to E:.

## 1. Motion regression gate

`scripts\gesture_gate.ps1` on the four historical recordings (list now explicit): **no
regression in all five configurations** (`reports/b14/gate_frozen.log`). The new sessions are
evaluated separately (`MOTION_BENCHMARK_014.md`).

## 2. Full application, combined workloads (replayed hand recording, 45 s, `reports/b14/modes.json`)

| Scenario | Processed / dropped | Capture → recognition median / p95 / max (ms) | UI lateness p99 / max (ms) | App CPU | RSS | Webcam media in |
|---|---|---|---|---|---|---|
| Normal | 1351 / 0 | 10.25 / 14.75 / 36.7 | 3.3 / 42 | 2.45 % | 261 MB | – |
| Gaze point + heatmap | 1351 / 0 | 10.08 / 13.11 / 19.0 | 5.3 / 54 | 3.53 % | 289 MB | – |
| **Studio: both cameras + gaze + friend's gaze, encrypted session (protocol 2)** | 1351 / 0 | 10.12 / 13.08 / 22.0 | 6.3 / 67 | 3.82 % | 329 MB | **23.9 / s**; encode 0.85 ms, decode 0.14 ms, 0 unsent |

Compared with Brief 013: the same latency and CPU. The session encryption adds no
measurable cost.

**Stalls:** the stall attribution recorded stalls only **outside** the measured replay. At
about −5 s, 235–468 ms while the windows are first shown and styled. At +46 s, 412–435 ms during
shutdown (thread joins). The Brief 013 stall *inside* the gaze + heatmap replay (507 ms) was
**not reproduced** in this brief (three runs of that scenario across Briefs 013–014). It
remains unattributed. Its absence in a few runs does not show that it is fixed.

## 3. Shared Feed player (WebView2 process)

While a Short plays: 0.80–0.90 GB across the 8 WebView2 processes and the player process,
0.7–1.3 % of the machine's CPU (`reports/b14/webview2_player.json`). It runs only while the
Guest has the Shared Feed window open. Sync traffic is about 130 bytes per second.

## 4. Session connects

200 sequential encrypted joins: median 25 ms, max 36 ms, 0 failures
(`reports/b14/session_tls_stress.txt`).

## 5. Not measured

Voice and effects (not implemented). Two computers. Long-run memory growth (the B–F endurance
runs remain unauthorised). The motion engine on low-end hardware.
