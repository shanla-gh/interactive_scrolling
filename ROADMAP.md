# Roadmap

## Product identity (Brief 013, CP 102.1)

Interactive Scrolling is a **YouTube-focused social application with computer-vision
interaction**: hands-free YouTube Shorts control, Doomscroll Together and Doomscroll Studio
for two people, entertaining visualization, and personal digital-wellbeing reports. It is
**not** a universal Windows controller. Air Click, custom website profiles and other media
platforms remain possible expansion areas. The gesture engine stays decoupled from YouTube
actions (gestures map to actions through the dispatcher), so that expansion stays technically
possible. No unrestricted desktop clicks or new website automation are planned now.

All camera processing stays on the user's computer; only pretrained local models and
deterministic rules are used (no cloud inference, no language models). Development happens
in a **private** repository; public distribution (a separate repository, its licence and
whether it carries source) is the Director's open decision (`docs/DISTRIBUTION_STRATEGY.md`).

*Earlier vision (Brief 003): a lightweight, free and open-source webcam application for
ordinary Windows laptops. The open-source part is no longer assumed (Brief 013).*

## Approved future roadmap (preserved, Brief 013 CP 102.2)

Doomscroll Studio; Shared Feed; Dual Feed; per-feed control permissions; voice chat;
in-session text chat where retained in scope; Watch Studio; a collaborative video queue;
dynamic Watch Studio gesture mappings; the Black / Gray / White three-position sliding toggle;
the Doomscroll / Watch two-position sliding toggle. Persistent accounts, friends, messaging and
broader social infrastructure are **conditional** future features. No mandatory account
system.

## Control system

Hand gestures are the only control input. All gestures work with either hand.

| Gesture | Default action |
|---|---|
| Index finger moves up | Next YouTube Short (touchscreen direction, Brief 004) |
| Index finger moves down | Previous YouTube Short |
| Index finger swipe right (your right) | Next browser tab (to the right) |
| Index finger swipe left (your left) | Previous browser tab (to the left) |
| Single-hand half-heart, held | Like the current Short |
| Open-palm stop pose, held | Pause / resume |

The four swipes are one gesture family: the index fingertip of a pointing hand moving in one
direction - a finger flick, a wrist turn or a small hand movement. Tab navigation stays inside the active window of the
supported browser; it never switches other Windows applications. Shorts actions (next,
previous, like, pause) stay restricted to a valid Shorts tab.

Eye and face tracking never control anything.

## Milestones

| Phase | Scope | Status |
|---|---|---|
| **M0** Project Foundation | Repository, environment, architecture, tests, CI, docs | Completed |
| **M1** Computer Vision & Live Visualization | Webcam, hand tracking, skeleton, motion engine, desktop UI | Completed (Director verified) |
| **M2** Gesture Recognition Engine | Temporal recognizers, presets, safe activation modes | Technically verified; Director verification pending; partly superseded by M4 |
| **M3** YouTube Shorts Integration | Companion extension, loopback bridge, confirmed actions, local events | Technically verified; Director verification pending |
| **M4** Gesture Refinement & Browser Tab Control | Four-direction index-finger swipes, half-heart like, calibration settings, tab navigation, gesture benchmark | Brief 003 |
| **M5** Three UI Modes | Developer Mode, Content Creator overlay (incl. transparent background), Background (tray) Mode, visual customization, shared runtime | Brief 003 |
| **M6** Anti-Doomscroll & Daily Reporting | Session accounting, Daily Activity Report, Gesture Performance Report, limits and Reality Checks, Doomscroll Index | Brief 003 |
| **M7** Progressive Clown Transformation | Local face landmarks, progressive clown AR effect | Brief 003 |
| **M8** Passive Eye Analytics | Screen-facing / looking-away / unknown estimation, blinks, Visual Behavior Report | Brief 003 |
| **M9** Doomscroll Wrapped | Daily and session summary, 1080x1920 PNG export | Brief 003 |
| **M10** Minimal Co-op Doomscroll | Two-person host/guest gesture control of one Shorts feed over a private LAN session | Brief 003 |
| **M11** Packaging & Release Candidate | Windows distribution, setup guide, clean-environment validation | Brief 003 |
| **Beta stabilization** (Brief 004) | Root-cause analysis of the Director's test, gesture engine rework, diagnostics, Practice and Quick Calibration, browser reliability, benchmark and Audit 006 | Implemented; Director beta validation pending |
| **Computer Vision Foundation & Pre-Data Engineering** (Brief 016A, M152-M165) | Computer Vision Engine 1.0 (module ownership, on-demand optional modules, one per-frame path for live and replay, measured status), frame truth (exact repeats, unique fps), RGB hand feedback (product), research lab with frozen movement-level rules, D016 session adapter, synthetic trajectories, phase-lifecycle / circle / Double Fist candidates, causal temporal ML, tracker and pipeline benchmarks, Watch Studio in-process hosting probe, gaze preparation | Implemented; recognition unchanged (gate ×5); no candidate promoted; real data needed for 016B |
| **Product & Design Evolution II** (Brief 015.2, M136-M151) | Browser-test root cause; action registry with Auto Scroll, Refresh and speed; custom effects; previous / next previews; voice input meter, push-to-talk, device loss and reconnect; Watch Studio with a shared queue (development feature); room text chat; Settings 2.0; UI 2.0 (workspace tabs, own icons, responsive rows, 100-200 % review, accessibility test); multiplayer reliability; research readiness gate and unique-frame analysis; data collection guide reviewed (tiers, pilot) | Implemented; engine frozen (gate: no regression ×5); Dual Feed redesigned but not built; application identity, two-computer validation and Director validation pending |
| **Product & Design Evolution I** (Brief 015, M117-M135) | Preview frames at painted sharpness; YouTube app-identity mechanism (identity itself blocked on a signing certificate); Computer Vision research lab (raw-video recording incl. live in-app sessions with consent, video import, replay, annotation, protected datasets, failure analysis, camera benchmark) and the Director Data Collection Guide; voice for Doomscroll Together (WebRTC in WebView2, explicit two-step activation); playback speed and Shared Feed speed / ownership; multiplayer connectivity research and a two-computer protocol; searchable Settings, three-tab Diagnostics, Reduced Motion, accessibility and multi-DPI review | Implemented; engine frozen (gate ×5); UI 2.0 redesign, Auto Scroll, Refresh, previews, effects, chat, Watch Studio and Dual Feed deferred; voice not validated on two computers; Director validation pending |
| **Motion Engine 4.0 investigation, encrypted session, WebView2 Shared Feed** (Brief 014, M104-M116) | New-recording inventory and separation, time-aligned motion scoring, root causes on real data (phase lock after a missed first stroke, pose under motion, open-palm whole-hand exclusion, flick-recovery wait), 11 experiments incl. a learned model and a pose-free recognizer (none adopted), independent H013-01 evaluation; TLS 1.3 for the whole Co-op session; WebView2 Shared Feed player with sync measurements; look-away study | Implemented; **motion targets not met on independent data**; Shared Feed needs an application identity (YouTube RMF) before release; voice, Dual Feed and effects deferred; two computers untested |
| **Motion Engine 3.0, independent media and gaze intelligence** (Brief 013, M91-M103) | Motion-failure investigation (missed outward strokes, returns, personal-calibration asymmetry), motion-cycle memory for missed finger strokes, bounded personal calibration, experiment ledger and lab, Brief 013 recording session; Normal Mode gaze fix, gaze feature flag for public builds, eye-disagreement gate; Shared Feed prototype with the official embedded player; TLS 1.3 webcam media at 24 fps | Implemented; motion targets **not met** on development data, no independent motion data yet; Shared Feed is a prototype (WebEngine not packaged); two-computer media and Director validation pending |
| **Gaze Engine 2.0, Doomscroll Studio foundation and playback control** (Brief 012, M78-M90) | Real-data gaze audit and Engine 2.0 (per-axis calibrated model, eye details, range check, One Euro), Calibration 2.0 with feedback and accuracy map, reliable open-palm Play / Pause, Doomscroll Studio workspace with mutual webcam sharing (VPN / same computer), sliding theme toggle, Watch Studio / Dual Feed rules | Implemented; vertical gaze accuracy below target, Shared Feed blocked (platform terms), two-computer media and long runs need the Director |
| **Gaze intelligence and public beta foundation** (Brief 011, M66-M77) | Screen-space gaze engine (physical-ray estimate, fixation filter), calibration and separate accuracy check, mapping into the Short, gaze point, trail, heatmaps with verified Short resets, Doomscroll Together gaze sharing (consent, encrypted network only), Director recording tools, per-user installer, resumable endurance queue | Implemented; real gaze accuracy, two-computer gaze sharing, long real-camera runs and Chrome need the Director |
| **Final UI and release foundation** (Brief 010, M54-M65) | Cinema workspace (Short in the centre, camera and gesture panel, collapsible Your session, Focus view, resizable regions), Black / White / Gray themes with runtime switching, Unified Settings (11 pages), gesture feedback with verified outcomes, diagnostics console, long-session stall investigation, first-navigation fix | Implemented; final UI validation, real-person and two-computer checks need the Director |
| **Motion engine 2.0 and real-time** (Brief 009, M45-M53) | Full-app mode benchmark (Broadcast complaint investigated), faster downward decisions at >= 22 fps, repaint loop fixed, camera limits measured, driver frame times recorded, eye and gaze overlay, gaze calibration tool, Wrapped eye line | Implemented; Broadcast feel, gaze accuracy and independent recognition data need the Director |
| **Product redesign** (Brief 008, M35-M44) | Normal Mode redesign (top bar, Now playing, session panel, diagnostics console), live Shorts preview via tab capture with preview-tab control, Doomscroll Together hardening and UI, Broadcast settings, natural clown makeup | Implemented; preview, visual and two-computer checks need the Director |
| **Product experience** (Brief 007, M26-M34) | Baseline gate, clearer status and layout, Broadcast Mode status/positioning/smoothing, transparency fill, first-use guide, endurance tooling | Implemented; visual and creator usability need the Director |
| **Pose-independent motion** (Brief 006, M19-M25) | Duplicate-hand fix, any-hand-shape engine, tracking-gap rules, trajectory overlay, frame-timing diagnostics | Implemented; whole-hand swipes and accidental swipes need the Director's judgement and a new held-out recording |
| **Motion-first gestures** (Brief 005, M12-M18) | Shared motion engine, fist swipes (experimental), downward-motion analysis, per-direction calibration, motion visualization | Implemented; fist control and downward comfort need the Director's validation and session-5 recordings |

Integration audits follow M4 (003), M6 (004), M10 (005), the beta stabilization (006), the motion-first work (007) and pose-independent motion (008), product experience (009), the product redesign (010), Motion Engine 2.0 (011) the final UI (012), gaze intelligence (013) Gaze Engine 2.0 / Doomscroll Studio (014) and Motion Engine 3.0 / independent media (015).

**Next (Brief 016A findings):** the Director records with `DIRECTOR_DATA_COLLECTION_GUIDE_016.md` (pilot first: unique fps is now visible in Diagnostics → Tracking). Then Brief 016B, on the annotated D016 sessions:
1. production baseline at the movement level with the frozen rules;
2. a learned stroke/return arbiter, with flick-with-dwell and rhythm as separate strata and the deliberate reversals as hard negatives;
3. Double Fist v2 sensitivity on D016-05;
4. a circle design decision with the Director;
5. gaze accuracy against the G sessions;
6. a Watch Studio hosting prototype with the separate window as fallback;
7. the gaze engine off the UI thread.

**Next (Brief 015.2 findings):** no further product run is needed first. The Director collects the *Essential* recordings of `DIRECTOR_DATA_COLLECTION_GUIDE_016.md`: the pilot first, about 60 minutes of recording in all. Then Brief 016, Computer Vision Evolution, on that data. Its first checks are the camera's real unique frame rate (15 per second was measured in evening light), the effect of MJPG recording, and the missed-stroke-then-return pattern. In parallel, when the Director decides: the application identity, which gates the Shared Feed, Watch Studio and the Dual Feed redesign; and a two-computer session for voice, Watch Studio and chat.

**Next (Brief 015 findings):** Brief 015.2 to finish UI 2.0 (main layout, compact controls, consolidated Settings) and the deferred product features (Auto Scroll, Refresh, action registry, effects, previous-Short preview, chat); the Director's data collection with `DIRECTOR_DATA_COLLECTION_GUIDE_016.md` (not before Brief 016 starts); then Brief 016, Computer Vision Evolution, on that data; the application identity (signing certificate) and a two-computer voice test when the Director authorises them.

**Next (Brief 014 findings):** a Director decision on interaction for scrolling series (the data shows that a missed first stroke can flip a whole series and that single movements are often ambiguous between stroke and return); pose-robust finger detection during fast motion; a fresh independent recording (H014-01) and 10 minutes of ordinary activity; an application identity (MSIX) for the YouTube player; a held-out gaze session for the look-away setting; two-computer verification of the encrypted session, webcam and Shared Feed; then voice (WebRTC in the WebView2 process) and a Dual Feed design that respects "one autoplaying player per screen".

**Next (Brief 013 findings):** a dedicated Motion Engine run driven by the Brief 013 recordings (`record_gestures.py --session 13`, right and left hand, plus a held-out session): fast flicks after tracking loss (NOT_ARMED), pose loss in flicks, the 15 fps behaviour and fist recall, scored against the CP 96.4 targets; a second protocol-2 gaze session held out; a packaging decision for Qt WebEngine (Shared Feed) and a policy review of Developer Policies III.I; TLS for the Co-op session channel; a two-computer session (media, Shared Feed) when authorised.

**Earlier (Brief 012 findings, now addressed in part):** protocol-2 gaze run (done, `GAZE_BENCHMARK_013.md`), Shared Feed decision (prototype, `SHARED_FEED.md`), media encryption (TLS 1.3, `MEDIA_SECURITY.md`).

**Earlier list (needs the Director):** gaze validation with a person (calibration, accuracy check, `scripts/record_gaze.py` recordings; `docs/milestones/BRIEF_011_VALIDATION.md`), a two-computer Doomscroll Together session with gaze sharing over a private VPN, authorization for the remaining long real-camera runs, the held-out gesture recordings, Chrome, and the signing decision; then public beta (clean-machine test, signed installer, download location). Postponed until after v1.0 (scope lock): active gaze control, gaze cursor, Air Click, eye-triggered actions, multimodal control, previews of unrelated tabs, multi-tab workspace, desktop control, Instagram Reels and TikTok, Doomscroll Together Full, relay or cloud infrastructure. Status of each checkpoint is tracked in
[PROJECT_STATUS.md](PROJECT_STATUS.md).

## Feature definitions (Brief 003)

* **Three UI presentation modes** - *Developer Mode* (full dashboard), *Content Creator Mode*
  (compact always-on-top overlay for OBS, optional transparent background), *Background Mode*
  (system tray with camera / Live Control status and emergency disable). Presentation modes
  are independent of the execution safety states *Tracking only*, *Gesture test* and
  *Live control*.
* **Transparent background** - optional person segmentation for the Content Creator overlay
  only. It is a presentation operation: the hand tracker always receives the original frame.
  No other background or camera effects (blur, colour replacement, silhouettes) are in scope.
* **Simple reporting** - today's scrolling duration, number and longest scrolling sessions,
  next/previous, tab-switch, like and pause/resume actions, confirmed gestures, action
  outcomes and gesture performance. No weekly, monthly or historical comparisons.
* **Anti-Doomscroll** (optional, reversible) - session limit, daily budget, Reality Check
  notifications, break reminders, user-controlled suspension of gesture scrolling.
* **Doomscroll Index** - a documented deterministic 0-100 score from scrolling time relative
  to the user's own goals. Entertainment and self-awareness only, not a medical assessment.
* **Progressive Clown Transformation** - the only AR face effect: red nose, partial and full
  clown makeup as the current scrolling session grows (default 10 / 20 / 30 minutes).
* **Passive eye analytics** - estimated screen-facing, looking-away and unknown time, blinks,
  tracking quality. Never used for control or enforcement; no attention, mental-state or
  addiction inference.
* **Doomscroll Wrapped** - a daily or session summary card exported as a 1080x1920 PNG.
* **Minimal Co-op Doomscroll** - one Host and one Guest; the Host's Shorts feed is the only
  feed (watched together through an existing screen-sharing app). Only small authenticated
  control events (next, previous, pause) travel between the two computers.

## Superseded by Brief 003

* Academic Comeback / Academic Relapse (switching to a study application, study protection,
  social-versus-study comparisons) - removed from the product.
* Windows application switching (Alt+Tab style) - not part of the product.
* Open-hand horizontal sweeps - replaced by index-finger swipes left/right.
* Thumbs-up like - replaced by the single-hand half-heart.
* Optional gaze heatmaps, weekly/monthly analytics - not required for the release candidate.
* Other face filters and camera effects - out of scope.
