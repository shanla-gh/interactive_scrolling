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
| M117 Baseline and execution | – | done (baseline recorded; this file kept current) | this file |
| M118 Video quality | – | **implemented and measured** (`aae6c92`): preview frames 354x630 → 474x842 for 474x842 painted, no upscaling; WebView2 quality is YouTube's adaptive choice | VIDEO_QUALITY_015.md |
| M119 Player identity | M118 | **mechanism implemented and verified locally** (`95b61df`); **identity blocked on the Director** (signing certificate, SDK) | PLAYER_IDENTITY_015.md |
| M120 Shared Feed completion | M119 | not started | |
| M121 Native voice | session security (Brief 014) | not started | |
| M122 Multiplayer reliability | – | not started | |
| M123 Previous / next previews | M118, M119 | not started | |
| M124 Playback actions | – | not started | |
| M125 Custom effects | M124 (confirmed events) | not started | |
| M126 Watch Studio | M119, M120 | not started | |
| M127 Dual Feed | M119 (one-autoplay rule) | not started | |
| M128 Text chat | M121 | not started | |
| M129 Camera / iPhone | – | camera benchmark tool done and run on the laptop webcam (MSMF and DirectShow: 60 fps request delivers 30 unique fps; 1080p request delivers 720p); iPhone options research and CAMERA_COMPATIBILITY_015 still to write; no iPhone connected (by the brief) | `reports/b15/camera_*.json` (local) |
| M130 CV research lab | M129 | **recorder, reader, replay, protocols implemented and tested** (`87464b1`); synthetic end-to-end recording verified (653 frames, 0 dropped, checksums ok, 29.3 fps measured); in-app natural-session recording not yet | tests/unit/test_research_lab.py |
| M131 Annotation and dataset | M130 | annotations, dataset manifest with holdout guard, annotation window and dataset CLI implemented and tested | research_annotate_015, research_dataset_015 |
| M132 Replay and failure analysis | M130, M131 | failure analysis implemented; run on dev session S13 right: flags the known phase lock in `b13_rhythm_up_x6` (missed up then down; suppressed up series) and the left/right reversals in `b13_left_x4`; replay of a research recording through the real tracker verified | research_analyze_015 |
| M133 Data collection guide | M129–M132 | not started | |
| M134 UI 2.0 | features | not started | |
| M135 Regression / performance / packaging | all | not started | |

## Latest verified commit

`95b61df` (M119).

## Outstanding problems

- (none yet)

## Next action

Commit the annotation window and dataset CLI checkpoint, then write CV_RESEARCH_LAB_015,
CAMERA_COMPATIBILITY_015 (incl. iPhone options, research only) and DATASET_PROTOCOL_016, then
the Director Data Collection Guide (M133) using only the tested commands above.
