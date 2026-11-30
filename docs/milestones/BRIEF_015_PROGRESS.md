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
| M120 Shared Feed completion | M119 | **speed and ownership added** (`5bef55a`): the feed carries the Host's real rate and name, guests follow through the IFrame API and report the applied rate; reliability as Brief 014; identity still blocked (M119) | test_coop_feed_rate, test_shared_feed |
| M121 Native voice | session security (Brief 014) | **implemented as a development feature** (`e52558c`, `b3f05db`): WebRTC in a WebView2 process, DTLS 1.3 / SRTP, explicit two-step activation, app-controlled permission gate, capture stops on every exit path; measured with synthetic audio; not validated on two computers | VOICE_ARCHITECTURE_015.md |
| M122 Multiplayer reliability | – | **done as far as one computer allows**: security preserved and extended to voice; NAT / VPN / STUN / TURN research with costs; two-computer protocol written; no second computer | MULTIPLAYER_CONNECTIVITY_015.md |
| M123 Previous / next previews | M118, M119 | deferred (platform rules; a previous-Short thumbnail belongs to UI 2.0) | PRODUCT_FEATURES_015 |
| M124 Playback actions | – | partially implemented: speed verified on real YouTube; Auto Scroll, Refresh, registry deferred; arbitration documented | |
| M125 Custom effects | M124 (confirmed events) | deferred (design in PRODUCT_FEATURES_015) | |
| M126 Watch Studio | M119, M120 | not started (conditions not met) | |
| M127 Dual Feed | M119 (one-autoplay rule) | not started (conditions not met) | |
| M128 Text chat | M121 | deferred (P2, design) | |
| M129 Camera / iPhone | – | **done as research preparation**: webcam measured (30 fps max; 60 fps / 1080p requests not honoured), storage need measured (286 MB/min), iPhone routes researched (Windows phone camera is Android-only), offline iPhone import implemented and verified with a generated HEVC VFR clip; no iPhone connected (by the brief) | CAMERA_COMPATIBILITY_015.md |
| M130 CV research lab | M129 | **done**: recorder, reader, replay, video import, protocols P00–P06 / N01 / S01 / G01–G02 with sync flash, live in-app research recording with per-recording consent, roles and ids (`5161583`, `d20c831`) | CV_RESEARCH_LAB_015.md |
| M131 Annotation and dataset | M130 | **done**: annotation window, dataset manifest, holdout protection (registered and legacy holdouts refused; spent holdouts stay spent) | DATASET_PROTOCOL_016.md |
| M132 Replay and failure analysis | M130, M131 | **done**: failure analysis and scoring; first run on S13 finds the known phase lock; precision unmeasured until annotated data exists | CV_RESEARCH_LAB_015.md §8 |
| M133 Data collection guide | M129–M132 | **done**: 28 recording cards with the 25 fields, generated from the protocol code; command forms run in PowerShell (`83bd46d`) | DIRECTOR_DATA_COLLECTION_GUIDE_016.md |
| M134 UI 2.0 | features | partially implemented: search, three-tab Diagnostics, Reduced Motion, accessibility audit, multi-DPI review and fixes; redesign not done | |
| M135 Regression / performance / packaging | all | done: gate ×5, suites ×3 (one pre-existing intermittent browser failure), combined benchmarks, 0.15.0b1 build and self-test | |

## Latest verified commit

`6aae236` (final code; documents follow).

## Outstanding problems

- (none yet)

## Next action

Brief 015 delivered (report, audit, validation checklist). Do not start Brief 015.2 or 016
automatically: the Director decides (recommendation: Brief 015.2).
