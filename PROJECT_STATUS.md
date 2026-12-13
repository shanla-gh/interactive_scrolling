# Project status

Source of truth for the current state of the project. Update it with every checkpoint.

| | |
|---|---|
| Version | 0.16.0a1 - alpha, **not released** (no tag) |
| Active work | Engineering Brief 016A complete (see the report). **Next: the Director's data collection** (`DIRECTOR_DATA_COLLECTION_GUIDE_016.md`, pilot first), then Brief 016B on that data |
| Motion Engine | **unchanged** in Brief 016A (gate: no regression ×5). Every 016A recognizer is research code that the app does not run; the phase-lifecycle candidate was rejected on real data |
| Engineering decision | NOT READY FOR PUBLIC RELEASE - MOTION ENGINE, YOUTUBE APP IDENTITY AND TWO-COMPUTER VERIFICATION REQUIRED |
| Repository | private development repository; public distribution undecided |
| Last updated | 2026-12-13 |

## Brief 016A in one paragraph

**Engine.**
* Computer Vision Engine 1.0 (`cve/`): one owner for camera, hand, motion, face and
  segmentation.
  * Modules run on demand.
  * Live and replay share one per-frame path.
  * Diagnostics show measured module status.
* No measurable cost against the previous pipeline (same input, 30 s runs).
* Frame truth: exact repeated frames are detected and shown as unique fps. It is recorded
  per research frame.
* Four defects found by the audit and fixed:
  * Copy diagnostics;
  * Tracking-tab details never refreshing;
  * segmentation switched off under a Studio share;
  * the alpha / beta label.

**Product.**
* RGB hand feedback: the hand changes colour only on confirmed actions.
  * Unified, Split or Static.
  * A drop-not-queue visual cooldown; no strobing; Reduced Motion respected.
  * Gesture Test is shown with dashed bones.
* The Watch Studio player can be hosted in-process (WebView2 probe). A 016B prototype is
  recommended.

**Research.** Done without new data and without opening protected recordings:
* Synthetic trajectories reproduce the phase lock.
* A phase-lifecycle candidate is better on synthetic data but worse on real data. Root
  cause: real flicks dwell at the top and return as fast as they went.
* Causal ML reaches about 80 % on stroke-vs-return decisions (speed rule 76 %).
* Circle: geometry alone gives about 2 false circles per minute.
* Double Fist v2: 0 false in 19.6 min; real sensitivity untested.
* The tracker lab shows motion blur, not the tracker, dominates loss.
* The D016 session adapter was verified with a synthetic pilot.

## Brief 015.2 in one paragraph

**Product.**
* An action registry and router: every action has one description and one outcome bus.
* **Auto Scroll** moves on after a Short has played through once, using YouTube's measured
  looping, never a timer. It never acts during an ad and is off unless switched on.
* **Refresh** reloads only your own browser.
* Custom memes, GIFs and sounds play on confirmed results only.
* Previous / next previews show only Shorts already seen.
* Voice gains a level meter, push-to-talk, device loss and Reconnect.
* **Watch Studio**: a shared queue and the official player in its own window, with the
  brief's gesture routing. It is a development feature until the app identity exists.
* **Room text chat**: plain text, memory only.
* Dual Feed was redesigned from the evidence ("Focus and Glance") but not built.

**Reliability.**
* The Brief 015 browser-test intermittency had a root cause (Edge sync), now removed.
* A simultaneous-join race was fixed.
* The first effect sound froze the window for 1 s; fixed.

**UI 2.0.**
* Settings in six categories.
* Workspace tabs and the app's own icons.
* Rows that compact instead of cutting words at 175-200 %.
* A smaller window minimum: 806 × 476.
* A permanent accessibility test.
* A 72-render review with five defects fixed.

**Research.**
* `repeated_failures` and `--unique-frames`.
* The laptop camera delivered only 15 unique images per second in evening light.
* The data collection guide is reviewed: 12 Essential recordings (60 min), and a pilot that
  must pass first.

**Recognition** is unchanged (gate: no regression ×5).

## Brief 015 in one paragraph

**Media and identity.** Live preview frames are now as sharp as they are painted. The YouTube
player can send an application identity in the Referer, but no identity exists: a Windows
package identity needs a signing certificate and SDK, which is the Director's decision.

**Voice.** Doomscroll Together has voice: WebRTC inside its own WebView2 process, DTLS-SRTP
(DTLS 1.3), Opus. It needs two explicit switches (voice, then microphone), and the app
grants the microphone permission itself. Capture stops on every exit path. It was measured
with synthetic audio on one computer; it is not validated on two.

**Computer Vision research.**
* Raw-video research recording, prompted or in a live session, with consent for each
  recording.
* Video import (iPhone HEVC), replay through the frozen engine, annotation, protected
  holdouts and failure analysis (it finds the known phase lock on historical data).
* A camera benchmark: the webcam delivers 30 fps at most.
* A 28-recording Director Data Collection Guide for Brief 016.

**Product.**
* Playback speed, verified on YouTube (which resets it on each new Short).
* The Shared Feed carries the speed and its owner.
* A connectivity study, with costs and a two-computer protocol.

**UI.** Searchable Settings, three-tab Diagnostics without settings, Reduced Motion, an
accessibility audit and a multi-DPI review with two defects fixed. The UI 2.0 redesign
itself, Auto Scroll, Refresh, previews, effects, chat, Watch Studio and Dual Feed are
deferred with designs.

Recognition is unchanged (gate ×5).

## Brief 014 in one paragraph

**Motion.** Measured on the Director's new sessions (development) and once on the independent
H013-01. The 0.13 engine gets 67 % of the prompted gestures on development data (22 wrong) and
64 % independently (6 wrong).

The dominant failure is a **phase lock**: a missed first stroke (the pose is lost in fast
motion, or the hand was re-detected while moving) lets its return fire as the opposite command,
and the whole series stays inverted. A single movement is often ambiguous between stroke and
return: amplitude is identical, and speed separates them in only 83 % of pairs. A learned
model reaches 75 %.

Eleven experiments, none adopted:
- a speed arbiter;
- pose relaxation;
- direction re-commit;
- lower distance;
- open-palm whole-hand swipes;
- a pose-free recognizer;
- a logistic model;
- downward-wait and flick-recovery changes.

True duplicates: 0. The decision-delay p95 (0.53–0.59 s) is the flick-recovery wait on
downward strokes.

**Security.** The whole Co-op session now runs over TLS 1.3, bound to the invitation code;
gaze sharing works on any private network.

**Shared Feed.** The player runs in WebView2 (+4 MB instead of +300 MB). Sync measured: median
position error 0.11–0.17 s, pause and resume in under 1 s. YouTube requires an application
identity in the Referer for desktop apps, which needs a packaging decision.

**Deferred:** gaze changes (the look-away candidate needs held-out data), voice, Dual Feed,
effects.

Details: [Brief 014 report](docs/milestones/BRIEF_014_REPORT.md),
[Audit 016](docs/audits/INTEGRATION_AUDIT_016.md),
[validation](docs/milestones/BRIEF_014_VALIDATION.md).

## Brief 013 in one paragraph

**Motion.** The reported failure (a missed up whose return became Down) has two causes:
- a rejected outward stroke opened no return cycle (77 of 258 real swipes came right after a
  rejected opposite candidate);
- the Director's saved calibration made down far easier than up.

Fixes:
- motion-cycle memory for missed finger strokes;
- bounded personal calibration (speed ≥ 1.8, the two directions ≤ 1.2 × apart; migrated
  once, with a notice).

On the development recordings with the Director's calibration: wrong direction 9 → 1, finger
up 4/8 → 8/8. Default settings unchanged; gate clean. The CP 96.4 targets (95 % recall and
precision, zero wrong, duplicates and negatives, p95 decision < 200 ms) are **not met**, and
**no independent motion data exists**. Fast flicks after tracking loss and 15 fps are
unresolved.

**Gaze.**
- Normal Mode fixed: gaze maps onto the browser's Short.
- A gaze feature flag (`build.ps1 -PublicBuild`).
- Eye-disagreement gate 0.25.
- On the fresh protocol-2 recording: 112 px, vertical thirds 7/8 (n = 8).
- Keep hidden in public builds.

**Media.**
- Shared Feed prototype with the official YouTube player (5/5 Shorts; not packaged).
- Webcam media over TLS 1.3 bound to the session key, 24 fps (was 8.6), LAN allowed with
  TLS.
- One computer only.

**Effects.** Deferred (architecture only).

Details: [Brief 013 report](docs/milestones/BRIEF_013_REPORT.md),
[Audit 015](docs/audits/INTEGRATION_AUDIT_015.md),
[motion benchmark](docs/benchmarks/MOTION_BENCHMARK_013.md),
[experiments](docs/benchmarks/MOTION_EXPERIMENTS_013.md),
[failure analysis](docs/benchmarks/MOTION_FAILURE_ANALYSIS_013.md),
[gaze](docs/benchmarks/GAZE_BENCHMARK_013.md),
[Normal Mode gaze](docs/benchmarks/GAZE_NORMAL_MODE_ANALYSIS_013.md),
[performance](docs/benchmarks/PERFORMANCE_013.md),
[Shared Feed](docs/architecture/SHARED_FEED.md),
[media security](docs/architecture/MEDIA_SECURITY.md),
[distribution](docs/DISTRIBUTION_STRATEGY.md),
[validation checklist](docs/milestones/BRIEF_013_VALIDATION.md).

## Brief 012 in one paragraph

The Director rejected the Brief 011 gaze in practice, and the real recordings showed why.

**Gaze Engine 2.0 (measured on the Director's three labelled recordings).**
- Cause: vertical gaze was measured against the eyelids, which follow the eye; the first calibration dot was not looked at; head terms did not generalize.
- Fix: a per-axis calibrated model (openness and the lid offset for vertical, per-eye offsets for horizontal), a calibrated-range check, a blink hold-off and One Euro filtering.
- Result: fixation error 202 / 246 / 477 → 164 / 163 / 261 px (−19 / −34 / −45 %, the last on the untouched session).
- The right vertical third (17–42 %) and right ninth (17–42 %) stay far below the 90 / 85 % targets. A second gaze run with the new eye-detail inputs (recorder protocol 2) is needed.

**Calibration 2.0.** A lead-in, 13 shuffled dots, measured feedback, an accuracy map and a viewing-position hint.

**Open palm.** The Director's resume attempts were cancelled for drift. The palm is now tolerant, holds through dropouts and toggles from the real state (extension 0.6.0, protocol 4).

**Doomscroll Studio.**
- The approved layout and opt-in mutual webcam sharing (VPN or same computer; verified between two processes).
- The integrated Shared Feed is **blocked**: retransmitting a Short is not permitted, and the embedded-player route needs checks.

**Other.** A sliding theme toggle, and Watch Studio / Dual Feed rules prepared.

Details: [Brief 012 report](docs/milestones/BRIEF_012_REPORT.md),
[Audit 014](docs/audits/INTEGRATION_AUDIT_014.md),
[gaze benchmark](docs/benchmarks/GAZE_BENCHMARK_012.md),
[calibration benchmark](docs/benchmarks/CALIBRATION_BENCHMARK_012.md),
[performance](docs/benchmarks/PERFORMANCE_012.md),
[validation checklist](docs/milestones/BRIEF_012_VALIDATION.md).

## Brief 011 in one paragraph

The app now estimates where you look on the screen and shows it on the Short, passively:
* **Engine** (`gaze/`): eye features with a quality gate, a calibrated physical-ray estimate
  (head angle + eyeball rotation intersected with the screen, chosen over six alternatives
  because head movement does not degrade it in simulation), a fixation filter, states.
* **Calibration** (9 dots + head sweep, ~25 s) and a **separate accuracy check** (12 other
  points + a grid inside the Short); calibration stored per screen and camera.
* **On the Short:** gaze point, trail, time-weighted heatmap (reset on a verified new Short, or
  recent viewing), opacity, outside-the-video and unavailable states.
* **Doomscroll Together:** optional gaze sharing (both consent, encrypted private network
  only, guest -> host, at most 10 per second, validated, display only), friend's marker,
  individual and participant-normalized combined heatmaps.
* **Tools and release:** Director gaze recording and evaluation, gaze endurance (20 min,
  bounded), resumable endurance queue, per-user installer (tested in isolation), signing
  options documented.

Real gaze accuracy is **unmeasured** (synthetic evidence only: about 0.15 of the Short's size at
fixation level). Two-computer sharing, the long real-camera runs B-F (need authorization) and
Chrome remain. Details: [Brief 011 report](docs/milestones/BRIEF_011_REPORT.md),
[Audit 013](docs/audits/INTEGRATION_AUDIT_013.md),
[gaze benchmark](docs/benchmarks/GAZE_BENCHMARK_011.md),
[heatmap benchmark](docs/benchmarks/HEATMAP_BENCHMARK_011.md),
[performance](docs/benchmarks/PERFORMANCE_011.md),
[validation checklist](docs/milestones/BRIEF_011_VALIDATION.md).

## Brief 010 in one paragraph

The Studio window became a cinema workspace:
* **Layout:** the live YouTube Short in the centre; the camera and gesture control on the
  left with a pinned emergency stop; a collapsible Your session panel (participants,
  Doomscroll Together, today, browser) on the right.
* **Workspace options:** resizable regions and Focus view.
* **Themes:** Black, White and Gray switch in about 40 ms and meet 4.5:1 contrast for
  readable text.
* **Unified Settings:** one window with 11 pages replaces five dialogs and the More menu.
* **Feedback:** a gesture feedback block shows the verified outcome.
* **Diagnostics:** the console got Camera and Eye tracking tabs and no longer refreshes hidden
  panels (Studio CPU 3.2 -> 2.5 % in replay).
* **Gaze:** an in-app gaze accuracy check is ready for a person.
* **Browser:** extension 0.5.1 fixes the first-navigation failure on real YouTube (25/32 ->
  20/20).

The motion engine is unchanged (gate clean). A 60-minute live-preview session on the real
camera had no stalls, 0 dropped frames and no memory growth; the other long scenarios were
stopped by the environment for low memory and need a re-run. Real gaze accuracy, independent
recognition data, two computers and the Director's visual acceptance remain. Details:
[Brief 010 report](docs/milestones/BRIEF_010_REPORT.md),
[Audit 012](docs/audits/INTEGRATION_AUDIT_012.md),
[UI validation](docs/milestones/UI_VALIDATION_010.md),
[performance](docs/benchmarks/PERFORMANCE_010.md),
[gestures](docs/benchmarks/GESTURE_BENCHMARK_010.md),
[validation checklist](docs/milestones/BRIEF_010_VALIDATION.md).

## Brief 009 in one paragraph

A full-application replay benchmark ran identical hand input through every presentation mode:
recognition latency is about 10 ms median in all of them and the recognized gestures are
identical, so no mode-specific recognition defect exists in replay. On the real camera,
however, frames were lost at the capture handoff (up to 5 %, most in Broadcast Mode with every
optional model) because the webcam delivers bursts; a two-frame bounded buffer removed that
(39.5 -> 0.0 dropped per minute). Downward swipes (previous Short) now fire sooner at >= 22 fps
(255 -> 192 ms finger, 432 -> 367 ms whole hand), the Broadcast overlay no longer repaints in a
loop (CPU 6.1 -> 4.4 % with everything on), display smoothing lags less, the real camera limit
(720p at 30 fps) is documented, driver frame times are recorded, and an optional eye and gaze
overlay shows an honest, quality-gated estimate (display only). False positives, repeated
gestures and gaze accuracy need new recordings or a person. Details:
[Brief 009 report](docs/milestones/BRIEF_009_REPORT.md), [Audit 011](docs/audits/INTEGRATION_AUDIT_011.md),
[performance](docs/benchmarks/PERFORMANCE_009.md), [gestures](docs/benchmarks/GESTURE_BENCHMARK_009.md),
[validation](docs/milestones/BRIEF_009_VALIDATION.md).

## Brief 008 in one paragraph

Normal Mode replaces the developer dashboard: a minimal top bar, the camera with a compact
Off/Test/Live strip next to **Now playing** - the Short from the user's browser, live in the
app through the extension's tab capture (one chosen tab, video area only, loopback, no
sound; gestures reach that tab while the app is in front) - and Browser, **Doomscroll
Together** and Today on the right, with a collapsible diagnostics console at the bottom.
Doomscroll Together gained host/join dialogs, invitations, private-network-only listening,
expiring codes, plain-language errors, reconnection and rate limiting. Broadcast settings make
the transparent background one click away; the clown effect is now makeup (nose, lips,
translucent white) instead of a mask and wig. Real-YouTube failures from Brief 007 were traced
to the test harness, and the Background Mode drop rate was re-measured (0.2/min with a new
Windows timer opt-out). The gesture engine is unchanged (gate: no regression). Open: two
computers, a real person for clown/transparency, the live preview and audio by the Director.
Details: [Brief 008 report](docs/milestones/BRIEF_008_REPORT.md),
[Audit 010](docs/audits/INTEGRATION_AUDIT_010.md),
[performance](docs/benchmarks/PERFORMANCE_008.md),
[validation](docs/milestones/BRIEF_008_VALIDATION.md).

## Brief 007 in one paragraph

The Director approved the feel of 0.6.0b1's motion recognition; it is frozen as a baseline and
unchanged (two false-positive and one low-frame-rate candidate were rejected by the new
regression gate). The product work was reviewed on rendered screenshots at 100-150 % scaling:
the camera pill no longer says LIVE, nothing is clipped, Gesture settings fits a laptop, and the
wording separates camera, gesture control and browser state. Broadcast Mode gained a
gesture-control chip, a working counters/session-timer layer, corner positioning with
off-screen recovery and display-only skeleton smoothing; the transparent background keeps
low-confidence clothing inside the person (synthetic evidence). A first-use guide, broadcast
and extension guides, and 55 minutes of automated endurance runs (no leaks, safe mode
transitions) complete it. Open: human visual checks, OBS's Windows Graphics Capture, a hidden-
window frame-drop finding, and an intermittent real-YouTube failure that the approved 0.6
code shows too. Details: [Brief 007 report](docs/milestones/BRIEF_007_REPORT.md),
[Audit 009](docs/audits/INTEGRATION_AUDIT_009.md),
[performance](docs/benchmarks/PERFORMANCE_007.md),
[validation](docs/milestones/BRIEF_007_VALIDATION.md).

## Brief 006 in one paragraph

The Director's session-5 recordings confirmed that downward finger swipes failed (5/10, with
7 events in the wrong direction). The main cause was not the recognizer's rules but tracking:
during fast movements MediaPipe reports the blurred hand twice for a few frames, which
cancelled the swipe and locked the recognizer into the wrong phase. With duplicates ignored,
downward finger swipes are 18/18 on all recordings (held-out left hand 5/5). Real use of 0.5
also showed downward attempts failing because the hand was not pointing, so swipes now work
with any hand shape by default: pointing hands as before, other shapes at the centre of the
hand after a brief pause. That path is weaker (33/44 on development data, 5/16 in the one
held-out look) and raises accidental swipes in ordinary activity (11 instead of 6 in 249 s);
"pointing finger only" remains. Details: [Brief 006 report](docs/milestones/BRIEF_006_REPORT.md),
[benchmark 006](docs/benchmarks/GESTURE_BENCHMARK_006.md),
[Audit 008](docs/audits/INTEGRATION_AUDIT_008.md),
[validation](docs/milestones/BRIEF_006_VALIDATION.md).

## Brief 005 in one paragraph

The Director's test after 0.4 showed that downward swipes *were* recognized in Live control
(13 in a minute) but 7 of them were correct "already at the first Short" refusals that looked
like failures, and that Quick Calibration had raised the up/down distance to 1.34 hand lengths
(recorded finger flicks: 8/8 -> 0/8 with those values). Both are fixed (calibration defect,
repair migration, clearer banner). Measurements show that a downward finger flick is
physically the same movement as the curl back after an upward flick, so finger-only "down"
depends on context; gesture recognition is now one motion engine with a finger detector and a
fist detector (palm centre, activated by a still fist), per-direction calibration, a motion
overlay and stored rejections. Fist control is experimental: it has no real recording yet.
Details: [Brief 005 report](docs/milestones/BRIEF_005_REPORT.md),
[benchmark 005](docs/benchmarks/GESTURE_BENCHMARK_005.md),
[Audit 007](docs/audits/INTEGRATION_AUDIT_007.md),
[validation](docs/milestones/BRIEF_005_VALIDATION.md).

## Milestones

| Milestone | Status | Evidence |
|---|---|---|
| M0 Project Foundation | COMPLETED | [M0](docs/milestones/M0_PROJECT_FOUNDATION.md) |
| M1 Computer Vision | COMPLETED (Director verified) | [M1](docs/milestones/M1_COMPUTER_VISION.md) |
| M2 Gesture Recognition | technical pass; superseded by M4 and Brief 004 | [M2](docs/milestones/M2_GESTURE_RECOGNITION.md) |
| M3 YouTube Shorts | technical pass; Director pending | [M3](docs/milestones/M3_YOUTUBE_INTEGRATION.md) |
| M4-M11 (Brief 003) | implemented; Director acceptance pending | [Brief 003 report](docs/milestones/BRIEF_003_REPORT.md) |
| Brief 004 beta stabilization | implemented; technical pass; Director validation and recordings pending | [Brief 004 report](docs/milestones/BRIEF_004_REPORT.md) |
| Integration Audit 006 | technical PASS; not a full pass | [Audit 006](docs/audits/INTEGRATION_AUDIT_006.md) |
| Brief 005 motion-first (M12-M18) | implemented; technical pass; fist control and downward comfort need real data | [Brief 005 report](docs/milestones/BRIEF_005_REPORT.md) |
| Integration Audit 007 | technical PASS; not a full pass | [Audit 007](docs/audits/INTEGRATION_AUDIT_007.md) |
| Brief 006 pose-independent motion (M19-M25) | implemented; technical pass; whole-hand swipes and accidental swipes need the Director | [Brief 006 report](docs/milestones/BRIEF_006_REPORT.md) |
| Integration Audit 008 | technical PASS; not a full pass | [Audit 008](docs/audits/INTEGRATION_AUDIT_008.md) |
| Brief 007 product experience (M26-M34) | implemented; technical pass; visual and creator checks need the Director | [Brief 007 report](docs/milestones/BRIEF_007_REPORT.md) |
| Integration Audit 009 | technical PASS; not a full pass | [Audit 009](docs/audits/INTEGRATION_AUDIT_009.md) |
| Brief 008 product redesign (M35-M44) | implemented; technical pass; preview, visual and two-computer checks need the Director | [Brief 008 report](docs/milestones/BRIEF_008_REPORT.md) |
| Integration Audit 010 | technical PASS; not a full pass | [Audit 010](docs/audits/INTEGRATION_AUDIT_010.md) |
| Brief 009 Motion Engine 2.0 (M45-M53) | implemented; technical pass; Broadcast feel, gaze accuracy and independent recognition data need the Director | [Brief 009 report](docs/milestones/BRIEF_009_REPORT.md) |
| Integration Audit 011 | technical PASS with one open intermittent test | [Audit 011](docs/audits/INTEGRATION_AUDIT_011.md) |
| Brief 010 final UI and release foundation (M54-M65) | implemented; technical pass; final UI, gaze accuracy, independent recognition data, endurance re-run and two computers need the Director | [Brief 010 report](docs/milestones/BRIEF_010_REPORT.md) |
| Integration Audit 012 | technical PASS; long-session evidence partial | [Audit 012](docs/audits/INTEGRATION_AUDIT_012.md) |
| Brief 011 gaze intelligence and public beta foundation (M66-M77) | implemented; technical pass; real gaze accuracy, two-computer gaze sharing, long real-camera runs and Chrome need the Director | [Brief 011 report](docs/milestones/BRIEF_011_REPORT.md) |
| Integration Audit 013 | technical PASS; gaze accuracy and two computers unverified | [Audit 013](docs/audits/INTEGRATION_AUDIT_013.md) |

## Recognition results (development data from one person; all four real recordings)

| Category | 0.6.0b1 (any hand shape) | Notes |
|---|---|---|
| Finger down / up | 18/18 / 8/8, 0 wrong direction | 0.5 on session 5: 5/10 with 7 wrong |
| Fist up / down / left / right | 5/8, 3/8 (1 wrong), 5/8, 7/8 | 0 with pointing finger only |
| Open hand left / right | 6/6 / 6/6 | 0 in 0.5 |
| Held-out look (left hand, before the last iterations) | finger 5/5; whole hand 5/16 | the only independent result |
| Ordinary activity (249 s) | 11 false events | 6 with pointing finger only |
| 15 fps / 10 % frame loss (synthetic) | finger up 4/8 (3 wrong) / 6/8 (2 wrong) | missed flicks let their return through |
| Half-heart, stop | unchanged from 0.5 | |

## Test results (2026-11-29, Brief 012)

| Command | Result |
|---|---|
| `ruff format --check` / `ruff check` | clean |
| `pytest` x 3 | 946 passed, 0 failed, 6 skipped each (exit 0) |
| `pytest tests/hardware --hardware` | 5 passed |
| Browser fixture tests | 24 / 24 in every full run |
| Real YouTube (`--live-youtube`) | 12 / 12 after switching off occlusion tracking for the off-screen test browser (8 / 10 before) |
| Gesture regression gate | no regression in all five configurations |
| Mode benchmark (9 scenarios incl. Studio media) | recognition 10.1-10.5 ms median, 0 dropped, same 12 gestures |
| Packaged build `--self-test` | PASS (0.12.0b1) |

## Test results (2026-11-29, Brief 011)

| Command | Result |
|---|---|
| `ruff format --check` / `ruff check` | clean |
| `pytest` x 3 (+ 1 after the last changes) | 899 passed, 0 failed, 6 skipped each (exit 0) |
| `pytest tests/hardware --hardware` | 5 passed |
| Browser fixture tests | 21 / 21 in every full run |
| Real YouTube (`--live-youtube`) | 18 / 21 (3: Edge put its own tab in front mid-action) |
| Gesture regression gate | no regression in all five configurations |
| Packaged build `--self-test` | PASS (0.11.0b1) |
| Gaze endurance (20 min, automated) | memory +0.05 MB/min, all gaze structures bounded |

## Test results (2026-11-29, Brief 010)

| Command | Result |
|---|---|
| `ruff format --check` / `ruff check` | clean |
| `pytest` | 849 passed, 0 failed, 6 skipped in the two final runs (848 in the run before the last fix) |
| `pytest tests/hardware --hardware` | 5 passed |
| Browser fixture suite x 10 | 210 / 210 |
| Real YouTube (`--live-youtube`) | 20 / 20 after the extension fix (25 / 32 before) |
| Gesture regression gate | no regression in all five 0.6.0b1 configurations |
| Packaged build `--self-test` | PASS (0.10.0b1) |

## Performance (see docs/benchmarks/PERFORMANCE_010.md)

| Measurement | Result |
|---|---|
| Replay, 10 scenarios, capture -> recognition | about 10 ms median, <= 22 ms p99, identical gestures |
| Studio app CPU (replay) | 3.15 -> 2.45 % (3.85 -> 3.08 % with preview) |
| Theme switch | 37-48 ms (application-wide stylesheet would be 380 ms) |
| Endurance run A (60 min Studio + real live preview) | 0 mid-run stalls, 0 dropped frames, no memory growth, no machine pauses |
| Endurance runs B-F | not run (stopped for low system memory) |

## Director validation

Nothing in Briefs 002-004 has been verified by the Director yet (M1 was). Start with
[BRIEF_010_VALIDATION.md](docs/milestones/BRIEF_010_VALIDATION.md) (about 30 minutes; optional gaze check, held-out recordings and two computers); the older
[checklist](docs/milestones/DIRECTOR_ACCEPTANCE_CHECKLIST.md) covers the remaining Brief 003
features (OBS, co-op on two PCs, packaging on a second PC).

## Known issues and limitations

| Severity | Issue |
|---|---|
| High (gaze) | Real gaze accuracy measured on the Director's recordings: fixation error 164-261 px; right vertical third 17-42 %, right ninth 17-42 % (targets 90 / 85 % not met); vertical gaze limited by the inputs; large head movements hide the point |
| High (verification) | Final UI and Doomscroll Studio not yet accepted by the Director; no independent labelled gesture recordings; Doomscroll Together, Studio webcam sharing and gaze sharing not tested on two computers |
| Medium (blocked) | Integrated Shared Feed blocked (platform terms; embedded-player route unverified); bidirectional Studio gaze depends on it |
| Medium | Real-camera endurance runs B-F not run (Brief 011 requires the Director's authorization; resumable queue ready); gaze on a real face over a long session unmeasured |
| Medium | Gaze: low light unrecorded; squinting reads as looking down (now hidden when outside the calibrated range); the friend's gaze lags by the screen-sharing delay |
| Medium | False positives unchanged (11 / 249 s any shape, 6 finger only); rapid repeats unmeasured; 15 fps wrong-direction events unchanged |
| Medium | Camera limited to 30 fps; recognition on arrival times (driver times reliable but no labelled comparison yet) |
| Low | OBS Window Capture (Windows 10 method), Chrome (manual only: branded Chrome ignores command-line extensions), multiple monitors and 2560 x 1440 untested; packaged build unsigned; installer not tested on a clean machine |
| Low (test environment) | Real-YouTube test: the off-screen test browser was marked hidden by Chromium's occlusion tracking; fixed in the test (see Brief 012 report); one run in which YouTube never loaded the video |
| Low | Studio webcam sharing refused on a plain LAN until app-level encryption exists; clown and eye vectors not in the shared picture |

## Commits for Engineering Brief 012

```
f52f779 docs: Brief 012 gaze and calibration benchmarks, Studio, media, playback and Watch Studio architecture, validation checklist, changelog, roadmap and status
b57bc60 test(live): no Chromium occlusion tracking for the off-screen test browser
538f2ac chore(scripts): remove temporary data folders at exit; Studio benchmark scenarios
cebe6fe feat: viewing-position hint after calibration; Watch Studio / Dual Feed rules
c03c42a feat(studio): one Studio header with the camera button; Shared Short status; 0.12.0b1
5f3d524 fix(gaze): never continue a gaze trail onto another Short
b8c5ca0 feat(studio): Doomscroll Studio workspace and mutual webcam sharing foundation
f447f53 feat(ui): Director-approved sliding theme toggle (Black - Gray - White)
ebb93d9 feat(playback): reliable open-palm Play/Pause toggle
9b05486 feat(gaze): Gaze Engine 2.0 and Calibration 2.0 from the Director's real recordings
```

Followed by the audit, report and status documentation commit.

## Commits for Engineering Brief 011

```
68c6c9f feat(gaze): screen-space gaze engine, calibration, video mapping, heatmap and shared gaze
95eb3d5 feat(gaze): recording and evaluation tools, smoother heatmap, gaze benchmarks; fix start-up
81115d2 feat: gaze endurance and resumable endurance queue; 0.11.0b1
104e097 chore(screenshots): show the Doomscroll Together sharing section in the gaze settings shots
6a7d43d feat(packaging): per-user installer and uninstaller; gaze docs
ebb5a2e docs: Brief 011 benchmarks, guides, distribution, validation checklist and report
b488ff7 fix: uninstaller removes its temporary copy; diagnostics label; Brief 011 audit, results and screenshot script fixes
```

## Commits for Engineering Brief 010

```
062e3d2 feat(ui): cinema workspace, Black/White/Gray themes and Unified Settings
7ee8f99 feat(ui): visual review fixes, compact layouts and stall instrumentation
70567be fix(extension): wait for the first Short to start playing before the first navigation
e8be25c feat: gaze accuracy check, accessible theme tokens, Brief 010 docs and tools
4efc5b5 fix(ui): pin the emergency stop, no initial focus ring; Brief 010 report, audit and records
```

## Commits for Engineering Brief 009

```
6c19c42 feat(gestures): confirm low downward swipes on a clear slow-down at well-sampled frame rates
19b6ea4 style: format and lint the decision-delay analysis script
481fcc5 perf(ui): stop the repaint storm while feedback fades; cross-mode recognition test
79950e9 perf(broadcast): less display-smoothing lag (beta 0.2 -> 0.5), measured on the recordings
6e271dc feat(camera): record the driver's frame sample times; measured camera limits and delivery
bf4c41e feat(eyes): optional eye and gaze overlay with an honest, quality-gated gaze estimate
4177cec feat(eyes): gaze calibration evaluation tool (9 calibration, 8 separate evaluation points)
6395bf0 feat(wrapped): optional eye analytics line (estimated, with unknown time shown)
e529f28 feat(recordings): rapid-repeat recording session and scorer labels for held-out evaluation
a92ef38 perf(pipeline): two-frame bounded handoff so camera bursts no longer lose frames
(plus the commit with this status update)
```

## Commits for Engineering Brief 008

```
0d38e19 feat(browser): live Shorts preview through tab capture, with preview-tab control
5b44f5b feat(coop): private networks only, expiring invitations, plain-language refusals, reconnect
8900261 feat(ui): Normal Mode redesign with Now playing, Doomscroll Together, Broadcast settings and natural clown makeup
e0a3873 feat(clown): feather the white makeup towards eyes, brows and lips; preview and live tools
0ad7ab6 docs(coop): Doomscroll Together user guide, security and trust assumptions; overhead benchmark
48df125 test(live): close Edge first-run tabs and accept the post-consent /shorts URL; record failures
b2a97bd fix: background timer opt-out, a real 'Remove' for Doomscroll Together guests, Broadcast settings fits 150 %
026d08d docs: Brief 008 architecture, guides, performance and validation; version 0.8.0b1
(plus the commit with this status update)
```

## Commits for Engineering Brief 007

```
ebdc193 test(gestures): freeze the 0.6.0b1 recognition baseline and add a regression gate
c4fe51e feat(ui): clearer status, wording and layout; Broadcast Mode positioning and status
11085ea feat(broadcast): keep low-confidence clothing inside the person in the transparent overlay
2a7f749 test: stability sessions in Broadcast and Background Mode, with optional models and mode cycling
e97294e feat(ui): first-use guide, extension setup without broken paths, guides and capture check
```

Followed by the documentation commit (audit 009, performance, validation, version 0.7.0b1).

## Commits for Engineering Brief 006

```
e4b8237 fix(gestures): ignore momentary duplicate detections of the moving hand
bdaf899 feat(gestures): recognize swipes with any hand shape in one motion engine
6ef5d6c feat(diagnostics): show the measured trajectory and report frame timing and duplicates
```

Followed by the documentation commit (benchmark 006, Audit 008, guides, version 0.6.0b1).

## Commits for Engineering Brief 005

```
cc85442 fix(calibration): stop slow returns from raising the swipe thresholds
c221a94 feat(diagnostics): keep meaningful gesture rejections in the local statistics
cc930ce feat(gestures): one motion engine for finger, fist and palm swipes
12a8f7c feat(gestures): remember fist movements that were not activated
1b22049 feat(calibration): personal distances per direction and for fist swipes
69458bc feat(ui): choose finger or fist swipes, practise and calibrate both
b52d13e feat(ui): show the measured stroke on the video
0e3b787 fix(gestures): never remember a fist swipe's return as a stroke of its own
2965ed4 feat(ui): say that a boundary refusal recognized the gesture; add the Brief 005 recording
```

Followed by the documentation commit (benchmark, audit, guides, version 0.5.0b1).

## Commits for Engineering Brief 004

```
4a7ebad fix(browser): make Short navigation reliable and move finger up to next
8376755 feat(gestures): rework swipe arming, pose rule and diagnostics from real-data analysis
dc12201 feat(gestures): explain rejections, export diagnostics and add Quick Calibration core
dc750f6 feat(ui): add Gesture Practice and Quick Calibration
f29a5d8 build: add the Brief 004 guided recording and its scoring
f4a8a31 build: compare a nearest-neighbour stroke classifier with the rules (Strategy D)
544887c style: mark the unused stroke duration in the classifier experiment
a4c216a feat(gestures): measure smoothing and frame-rate robustness; warn at low frame rates
e218663 feat(actions): let one quick gesture wait for the running action
5d592b7 test: keep every Brief 004 defect in the regression suite
775e186 docs: document Brief 004 results, guides and the beta validation procedure
```

```
9faf843 test(live): keep the Shorts tab in front for every action and report the refusal
```

Followed by the audit/status documentation commit.

## Recommended next steps

1. Director: [BRIEF_012_VALIDATION.md](docs/milestones/BRIEF_012_VALIDATION.md) - update,
   reload the extension (0.6.0), Calibration 2.0 + accuracy map, the open palm, Doomscroll
   Studio on two computers over a VPN.
2. Protocol-2 gaze recordings (`scripts/record_gaze.py`), then a short second gaze-engine run
   on the eye-corner / lid / look-direction inputs and the 1280-pixel input.
3. Decide: the Shared Feed route (official embedded player with Qt WebEngine, or keep screen
   sharing); long runs B-F; deleting the 219 leftover temporary folders.
4. Only then Dual Feed and communication (they need the Shared Feed decision and media
   encryption).
