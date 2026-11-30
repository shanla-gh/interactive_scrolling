# Brief 015 progress (resumable)

Persistent progress record (CP 117.3). Updated at every checkpoint. If a run is interrupted,
continue from **Next action**. Nothing listed as "done" here is unverified.

## Baseline (2026-11-30)

| Item | State |
|---|---|
| Branch / HEAD | `main` at `dc184b6`, clean tree, **equal to `origin/main`** (the Director pushed Brief 014) |
| Version | 0.14.0b1 |
| Disk | C: 22 GB free (96 % used) - heavy outputs go to E: (806 GB free) |
| Memory | 4.8 GB of 15.6 GB available |
| Cameras | one: "HP HD Camera" (integrated) |
| WebView2 Runtime | 158.0.4370.45 |
| Tests (Brief 014 final) | 991 passed, 6 skipped |

## Execution order (dependency-aware)

1. M118 video quality → M119 player identity (P0)
2. M121 voice (P0)
3. M129–M133 CV research lab, dataset pipeline, data collection guide (P0, mandatory)
4. M122 multiplayer reliability / connectivity research (P0)
5. M120 Shared Feed completion, M124 playback actions, M125 effects, M123 previews (P1)
6. M134 UI 2.0 (P0, after features)
7. M135 regression, performance, packaging; Audit 017; report

## Milestone tracker

| Milestone | Prerequisites | Status | Evidence |
|---|---|---|---|
| M117 Baseline and execution | – | in progress | this file |
| M118 Video quality | – | not started | |
| M119 Player identity | M118 | not started | |
| M120 Shared Feed completion | M119 | not started | |
| M121 Native voice | session security (Brief 014) | not started | |
| M122 Multiplayer reliability | – | not started | |
| M123 Previous / next previews | M118, M119 | not started | |
| M124 Playback actions | – | not started | |
| M125 Custom effects | M124 (confirmed events) | not started | |
| M126 Watch Studio | M119, M120 | not started | |
| M127 Dual Feed | M119 (one-autoplay rule) | not started | |
| M128 Text chat | M121 | not started | |
| M129 Camera / iPhone | – | not started | |
| M130 CV research lab | M129 | not started | |
| M131 Annotation and dataset | M130 | not started | |
| M132 Replay and failure analysis | M130, M131 | not started | |
| M133 Data collection guide | M129–M132 | not started | |
| M134 UI 2.0 | features | not started | |
| M135 Regression / performance / packaging | all | not started | |

## Latest verified commit

`dc184b6` (Brief 014).

## Outstanding problems

- (none yet)

## Next action

Investigate the video-quality path (M118): the tab-capture preview pipeline
(`browser_extension/preview*.js`, `integrations/youtube/preview.py`) and the WebView2 player.
