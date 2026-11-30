# Brief 015.2 progress (Product & Design Evolution II)

Resumable execution state. Update at every checkpoint; continue from **Next action**.
Nothing listed as done here is unverified.

## Baseline (2026-11-30)

| Item | State |
|---|---|
| Version | 0.15.0b1 |
| HEAD | `5c13370`; **origin/main = 5c13370** (the Director pushed Brief 015; 0 unpushed) |
| Working tree | clean |
| Tests (Brief 015 final) | 1044 passed (2 runs), 1043 + 1 intermittent browser failure (1 run) |
| Disk | C: 22 GB free (96 % full) - nothing heavy on C:; E: 806 GB free |
| RAM | 15.6 GB, about 4 GB free while working |
| Engine | frozen since Brief 014 (`gestures/`, `motion/`, `gaze/`, `vision/` untouched) |

## Execution order (dependencies first)

1. M136 baseline and this tracker.
2. M137 intermittent browser failure (P0): root cause before more browser work.
3. M141 action registry, Auto Scroll, Refresh (P0): the routing foundation that effects,
   Watch and the UI depend on.
4. M138 video quality, M139 identity / Shared Feed (P0).
5. M140 voice evolution, M147 multiplayer (P0).
6. M148 research lab verification, M149 guide review (P0).
7. M143 custom effects, M142 previews (P1).
8. M150 UI 2.0 and Settings consolidation (P0, built on the above).
9. M144 Watch Studio, M145 Dual Feed (P1, conditional), M146 chat (P2).
10. M151 integration, performance, packaging; Audit 018; documents.

## Milestone tracker

| Milestone | Status | Evidence |
|---|---|---|
| M136 Baseline | done | this file |
| M137 Intermittent browser failure | **fixed at the root** (`41b024d`): implicit Edge sign-in + sync installed AdBlock, whose welcome tab stole the active tab; test browsers now run without sync and with only our extension; teardown guard; 0/10 failures after vs 6/16 before | commit message |
| M138 Video quality | **measured** (`5276fdb`): paused same-frame SSIM vs the browser - 0.14 pipeline 0.90-0.94, auto 0.957-0.980, high 0.977-0.982; a measurement artifact found and removed | VIDEO_QUALITY_015.md |
| M139 Identity and Shared Feed | identity lifecycle + policy review documented (`5c4cb0e`); identity still needs the Director (certificate); speed following measured with the real player (`2fe188e`) | PLAYER_IDENTITY_015.md |
| M140 Voice evolution | input meter, push-to-talk, lost microphone, reconnect (`ab00623`); AEC/NS need the two-computer test | voice tests |
| M141 Action registry, Auto Scroll, Refresh | **implemented and verified** (`fb5ed8f`): registry + router + outcome bus; Refresh, speed toggle, Auto Scroll based on measured Shorts looping; live site: play-through counted, refresh succeeded | test_action_registry, test_auto_scroll_window, browser + live tests |
| M142 Previews and transitions | **implemented** (`ae4cf33`): strips from frames already shown, no fetching, no guessed next; no transition animation | test_feed_history |
| M143 Custom effects | **implemented and tested** (`cfdadaf`) | test_custom_effects |
| M144 Watch Studio | done (dc3af20, 53452d2) | Doomscroll/Watch capsule; shared queue (25 entries, 2 KB limit), Host-authoritative playback, official player in 16:9 WebView2 window; brief's gesture routing via `mapping_for`; queue end stops. Real player: playing in 3.9 s, seek verified. Development feature (no app identity). |
| M145 Dual Feed | done: redesign recommended, not built (1d9a96f) | DUAL_FEED_015_2.md, Focus and Glance; build after identity + two-computer session |
| M146 Room text chat | done (e4ffb51) | plain text, 300 chars, 3/s, approved session only, memory only |
| M147 Multiplayer reliability | done (df85f58) | simultaneous-join race found and fixed; session end under traffic; revocation; COOP.md connectivity |
| M148 Research lab verification | done (963b954, 2ed93f7) | repeated_failures, --unique-frames, 15.1 unique fps measured, readiness gate in CV_RESEARCH_LAB_015 §11 |
| M149 Data collection guide review | done (f662e42) | tiers (12 essential 60 min / 12 high value 26 min / 5 optional 10 min), pilot after D016-01, D016-07 other hand, Settings 2.0 paths, iPhone `--mirrored`; new commands run in PowerShell |
| M150 UI 2.0 | done (2a87d3b, f35eef0, 8552621) | workspace tabs, icons, responsive rows, 72-render review at 100-200 %, min 806x476, accessibility test, perf |
| M151 Integration and packaging | done (da24910, 1429b78, 173c17e) | gate x5 clean; suites 1084/0/1 x3; browser 29/29 x3; hardware 5/5; live pass; combined benchmark clean after the effect-sound fix; build 0.15.2b1 + self-test PASS; Audit 018 and all documents |

## Latest verified commit

`ae4cf33` (M142).

## Outstanding problems

- None open from M137/M141.

## Next action

Brief 015.2 complete. The push was refused by the permission system; the Director runs `git push origin main` (see the report's delivery state).
