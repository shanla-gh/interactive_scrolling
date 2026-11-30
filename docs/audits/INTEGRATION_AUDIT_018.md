# Integration Audit 018 (Product & Design Evolution II - Brief 015.2)

Date: 2026-12-01. Scope: the whole application at 0.15.2b1 (27 feature and fix commits on
top of 0.15.0b1, plus documents).

| Verdict | |
|---|---|
| Technical verification | Three runs on the final code: **1084 passed, 0 failed, 1 skipped** each, no warnings (skipped: the opt-in real-YouTube test, run separately and passing). Hardware (physical webcam): 5/5. Real YouTube (opt-in live test, now including the Auto Scroll loop and Refresh): pass. Browser end to end (Edge + extension): **29/29 in three of three directory runs**. Regression gate: no regression in all five configurations. Packaged self-test: PASS with an empty data folder. Lint and formatting clean. |
| Recognition | **unchanged and frozen**: no file under `gestures/`, `motion/`, `gaze/`, `vision/`, `core/`, `config/` changed (`git diff 5c13370..HEAD`) |
| Action layer | new registry and router; app actions (Auto Scroll, Watch) run through the same dispatcher, admission checks and outcome bus as browser actions |
| Session security | preserved: Watch and chat messages are accepted only after approval, with a fixed operation set or text rules, rate caps and the unchanged 2 KB limit; one race fixed (below) |
| Shared Feed / Watch Studio | development features until the application identity exists (blocked on the Director) |
| UI 2.0 | complete as a foundation; 72-render review clean; accessibility test permanent |
| Director validation | pending (`docs/milestones/BRIEF_015_2_VALIDATION.md`) |

## Areas reviewed

| Area | Result | Evidence |
|---|---|---|
| Browser-test isolation | root cause (Edge sync and sign-in), flags and teardown guard | `tests/browser_helpers.py`, browser runs ×3 |
| Action registry | registry consistent with the action sets and with the coop shared actions; one final outcome per record | `test_action_registry.py` |
| Auto Scroll | play-through from YouTube's loop; no ads; self-off after two failures; emergency stop; never automatic | `test_auto_scroll_window.py`, live test |
| Refresh / speed | extension 0.7.0; refresh waits for a new ready Shorts state | `test_playback_speed_browser.py`, live test |
| Effects | content validation, one per result, cooldown, mouse-transparent, local; sound off the UI thread | `test_custom_effects.py`, combined benchmark |
| Previews | only frames seen twice; unknown neighbours omitted | `test_feed_history.py` |
| Voice | meter, push-to-talk, device loss, reconnect | `test_voice_e2e.py`, `test_voice_webview2.py` |
| Watch Studio | queue rules (Brief 012 tables, single source), message size, routing, Host authority, session messages, real player | `test_watch_studio.py`, `test_watch_window.py`, `test_coop_watch.py` |
| Chat | approval, length, rate, control characters, plain text, memory only | `test_coop_chat.py` |
| Multiplayer reliability | simultaneous joins, end under traffic, revocation | `test_coop_reliability.py` |
| Research | rotation, mirroring, damaged files, repeated failures, unique frames, readiness gate | `test_research_lab.py`, `test_research_video_import.py`, `CV_RESEARCH_LAB_015.md` §11 |
| Architecture | layer rules hold (one violation found and fixed) | `test_architecture.py` |
| UI | multi-DPI, three themes, cut-text check, accessibility, performance | `ui_review_0152.py`, `test_accessibility.py`, `UI_DESIGN_SYSTEM_015.md` §6 |
| Combined performance | real webcam with Diagnostics, effects and voice: no drops, no stalls | `PERFORMANCE_015.md` §8 |
| Packaging | `dist\InteractiveScrolling-0.15.2b1-windows-x64.zip`, 166.3 MB (401 MB unpacked), extension 0.7.0 and the Qt Multimedia plugins inside; unsigned; no clean-machine test | `reports/b152/build.log`, `reports/b152/selftest.txt` |

## Defects found and fixed

| Defect | Found by | Fix |
|---|---|---|
| Browser tests failed intermittently (open since Audit 017): sync installed an extension whose welcome tab took focus | instrumented runs | test browsers without sync and with only the project's extension; a guard against pages opened by the browser |
| Of guests joining at the same moment, every one was told it had joined before most were closed as "session full" | new reliability test | the slot is claimed under the lock before the welcome |
| The first effect sound froze the window for about 1 s (Windows audio device opened on the UI thread) | combined benchmark | sounds play from a worker thread; regression test |
| Words cut at 175 / 200 %; window minimum wider than a 1920 px screen at 200 %; Watch squeezed vertically; a message overflowing the Short frame | UI review | responsive rows, a stack sized by the page on show, a scrolling Watch panel, a fitted message |
| The one-refresh-at-a-time guard read hidden text in icon-only rows | review of the compaction change | a flag |
| The first workspace control looked like the theme control | visual review | navigation tabs on the left |
| `actions` imported `integrations` (layering) | architecture test | routing moved to `watch.routing` |
| Co-op and media host threads could end with WinError 10038 when stopped | intermittent test warning (2 of 3 full runs) | quiet serve loop, as the browser bridge already had |
| Emergency stop did not reach Auto Scroll while gestures were off | window test | the emergency stop always switches Auto Scroll off |
| A Guest leaving a session kept playing the Host's last video | review | the Guest's player closes when it stops following |
| Damaged videos left a half-made recording folder on import | test | decoding is checked first |
| Four of 21 video-quality comparisons "failed" | inspecting the images | a measurement artefact (the screenshot re-rendered at scale); the app frame is fetched first |
| The camera share-mode control had no accessible name | accessibility test | named |

## Intermittent failures

None observed in the final runs. The Brief 015 browser intermittency was fixed at its root
(above). The WinError 10038 thread warning was fixed. Two full suites since that fix showed no
warning, nor did the three final suites.

## Open risks

1. The motion engine is still below its targets (frozen by design). Brief 016 needs the
   Director's data.
2. There is no application identity. The Shared Feed, Watch Studio and the Dual Feed wait for
   the Director's decision.
3. Voice, chat, Watch Studio and the Shared Feed are unvalidated on two computers and with
   people.
4. The laptop camera delivered 15 unique images per second in evening light. Recognition
   quality may depend on light more than on the engine.
5. No Narrator session; no real 1366×768 panel.
6. Effect sounds in the frozen build: the plugins are bundled, but no sound was played from
   the packaged executable.
7. The installer is unsigned, and no clean-machine test was run.
