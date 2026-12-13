# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.16.0a1] - alpha (not released; Director data collection next)

Engineering Brief 016A (Computer Vision Foundation & Pre-Data Engineering). **Gesture
recognition is unchanged**: the regression gate passes in all five configurations, and every
new recognizer is research code that the app does not run.

### Added

- **Computer Vision Engine 1.0** (`cve/`): one owner for the camera, hand, motion, face and
  segmentation stages.
  - Optional modules run on demand per consumer.
  - Replay and the live app share one per-frame hand path.
  - Diagnostics → Tracking shows each module's measured state, rate and cost.
- **Frame truth**: every frame is checked for being an exact repeat of the previous one.
  - Diagnostics show driver-reported, delivered and **unique** fps, the repeat share, frame
    intervals and approximate brightness, with a hint when the camera pads its rate.
  - Research recordings store the repeat flag per frame.
- **RGB hand feedback**: the hand overlay changes colour when an action is **confirmed**.
  - Modes: Unified RGB (default), Split by hand, Static; custom palette.
  - A 475 ms visual cooldown that drops rather than queues; no strobing; no fade under
    Reduced Motion.
  - Gesture Test shows dashed bones instead of a colour change.
  - A skeleton colour chosen earlier is kept (Static).
- **Research lab** (scripts only):
  - candidates on identical frames;
  - movement-level scoring with frozen rules and p50/p95/p99 latency;
  - degradations without interpolation (`dup15` = a padding camera);
  - failure timelines;
  - leave-one-recording-out ML with causal features;
  - D016 session adapter with holdout refusal;
  - tracker and pipeline benchmarks.
- **Research candidates**, not connected to Live Control:
  - phase-lifecycle recognizer (rejected on real data);
  - circular Refresh (too many false circles);
  - Double Fist with anatomical handedness (v2: 0 false in 19.6 min; real sensitivity
    untested).

### Fixed

- "Copy diagnostics" raised an error and copied nothing (a property called as a method).
- The camera and eye details in Diagnostics → Tracking never refreshed (they waited for tabs
  that no longer exist).
- Hiding the Broadcast overlay switched person segmentation off under an active
  background-removed Studio share. Share frames then stopped (fail-safe: no raw frame leaked).
- Offline replay ran its own copy of the per-frame steps, with the default motion settings
  only. It now runs the live pipeline's code (`cve/hand_stage.py`) and accepts the app's
  settings. Research analysis keeps the defaults on purpose, so results are reproducible.
- The version label said "beta" for every version.

## [0.15.2b1] - beta (not released; Director validation pending)

Engineering Brief 015.2 (Product & Design Evolution II). **Gesture and gaze recognition are
unchanged** from 0.15.0b1: no file under `gestures/`, `motion/`, `gaze/`, `vision/`, `core/` or
`config/` changed, and the regression gate passes in all five configurations.

### Added

- **Action registry and router** (`actions/registry.py`). Every action has one description:
  its target, whether it can be mapped or shared, and its effect trigger. Gestures, buttons,
  a friend and Auto Scroll request actions in the same way, and every final result is
  published once on an outcome bus.
- **Auto Scroll**: an explicit switch that moves to the next Short after a Short has played
  through once.
  - It uses YouTube's measured looping, never a timer.
  - It never acts during an advertisement.
  - It turns itself off after two failures and on emergency stop, and never restarts by
    itself.
- **Refresh**: reloads the Short's page in your own browser only; a friend cannot trigger it.
- **Custom effects**: your own image, GIF or WAV sound on confirmed results only.
  - Files are validated by content and size.
  - At most one effect plays per result, with a cooldown and a mouse-transparent layer.
  - Effects are local, and sounds never enter the voice call.
- **Previous and next previews**: strips of the neighbouring Shorts' last-seen frames, shown
  only if they were really seen.
- **Voice**: an input meter, push-to-talk with Hold to talk, immediate stop when the
  microphone disappears, and a Reconnect button. Mute / Unmute is also in the strip while
  your microphone is on.
- **Watch Studio** (development feature: no YouTube app identity yet):
  - a Doomscroll / Watch workspace switch;
  - a shared queue, Host-authoritative, using the Brief 012 permissions;
  - the official player in its own 16:9 window on each computer;
  - fixed gesture routing (seek ±10 s, open palm play / pause, up / down change the queued
    video, half-heart disabled);
  - when the queue ends, playback stops.
- **Room text chat**: plain text, 300 characters, three lines per second, only in an
  approved session, in memory only.
- **Settings 2.0**: six categories with search across all of them.
- **UI 2.0**:
  - workspace tabs;
  - the app's own line icons;
  - rows that compact instead of cutting words at 175–200 % scaling;
  - a window minimum of 806 × 476;
  - a Now playing card in Watch.
- **Research**:
  - a `repeated_failures` finding;
  - `--unique-frames` (repeated camera images in recordings and videos);
  - `--mirrored` import for front-camera videos;
  - damaged videos refused before anything is created.
- **Data collection guide** reviewed:
  - priority tiers (12 essential recordings, 60 min);
  - a pilot that must pass before anything else, now checking unique fps;
  - a new card for the other hand;
  - Settings 2.0 paths.
- **Measurement scripts**: `ui_review_0152.py` (72 renders, cut-text check),
  `benchmark_combined_0152.py` (real webcam, Diagnostics, effects, voice) and
  `probe_shorts_playback_0152.py`.

### Changed

- Video preview: measured against the browser with paused-frame SSIM (Automatic: median
  0.972). No new profile was needed.
- The browser extension is now **0.7.0**: playback-loop and advertisement state in the page
  reports, and `refresh_feed`. Reload it in edge://extensions.
- `COOP.md` states the connectivity limits plainly: direct connections on a local network
  or a private VPN, with no relay and no NAT traversal.

### Fixed

- **Intermittent browser test failures** (open since Brief 015): Edge's implicit sign-in and
  sync installed an extension whose welcome tab took focus. Test browsers now run with sync
  off and only the project's extension, and a guard fails a test if the browser opens pages
  by itself.
- **Simultaneous joins**: of several guests joining at the same moment, every one was first
  told it had joined. The slot is now claimed before the welcome.
- **The first effect sound froze the window for about 1 s**: sounds now play from a worker
  thread.
- At 175 % and 200 % scaling, words were cut in the top bar, the strip and Watch.
- The window minimum had grown wider than a 1920 px screen at 200 %.
- The "browser not connected" message overflowed the Short frame.
- The co-op and media host threads could end with WinError 10038 when stopped.
- The camera share-mode control had no accessible name.

## [0.15.0b1] - beta (not released; Director validation pending)

Engineering Brief 015 (Product & Design Evolution I). **Gesture and gaze recognition are
unchanged** from 0.14.0b1 (engine code untouched; regression gate passes five times).

### Added

- **Computer Vision research lab:**
  - raw camera recording with a time-aligned sidecar of landmarks and the engine's
    candidates, rejections and events; never blocks; drops recorded; storage preflight;
    checksummed manifest;
  - prompted protocols P00–P06, N01, S01, G01–G02 with gaze sync flashes;
  - live research recording inside the app (Settings › Privacy & system), with consent for
    each recording, a REC sign, a length limit, Ctrl+Alt+M / W / U markers, and a dataset
    role and id;
  - video-file import (iPhone HEVC, variable frame rate kept);
  - replay through the current engine (dry run);
  - an annotation window;
  - dataset manifests with protected holdouts;
  - failure analysis;
  - label-correct augmentation;
  - a camera benchmark.

  Recordings stay in `research_recordings/` and are never committed or uploaded.
- **Director Data Collection Guide** for Brief 016 (28 recordings with all 25 fields,
  generated from the protocol code, commands run in PowerShell) and the dataset protocol.
- **Voice for Doomscroll Together:**
  - WebRTC in its own WebView2 process: DTLS-SRTP (DTLS 1.3 negotiated), Opus, the
    browser's echo cancellation;
  - joining does nothing: voice and the microphone are separate explicit switches, and
    the app decides the microphone permission;
  - capture stops when switched off, when either person leaves voice, when the session
    ends and when the app closes;
  - signalling is signed, split into parts under the session's 2 KB limit, accepted only
    after approval, and rate-limited;
  - controls: voice, microphone, mute, mute friend, volume, devices, and speaking status
    in text.
- **Playback speed** (YouTube's own speeds) for the Short in the browser, read back from
  the page, re-applied once to each new Short (YouTube resets it; verified on the real
  site). Browser extension 0.6.3.
- **Shared Feed** carries the Host's real speed and the feed's owner; the Guest's player
  follows and reports the applied speed.
- **Live preview** frames as sharp as they are painted (capture and JPEG sized to the
  shown preview; quality setting in Settings › Browser).
- **YouTube app identity mechanism:** the player sends a configured package identity in
  the Referer. No identity exists yet: this needs a signing certificate and SDK, the
  Director's decision.
- **Searchable Settings.** Diagnostics in three observation tabs (Tracking / Performance /
  System & Logs) without configuration controls. Reduced Motion follows Windows'
  animation setting.

### Fixed

- The collapsed Diagnostics strip clipped its text at every display scale.
- The extension setup steps appeared twice on the Settings › Browser page.
- A research recording whose writer stopped by itself (low disk space) would not get its
  manifest.
- Two Settings controls had no accessible name.

### Not done (deferred to Brief 015.2, documented)

- UI 2.0 redesign of the main layout and the Settings categories.
- Auto Scroll, Refresh and the action registry.
- Previous / next previews.
- Custom effects and room chat.
- Watch Studio and Dual Feed (conditions not met).
- A two-computer validation of voice.

## [0.14.0b1] - beta (not released; Director validation pending)

Engineering Brief 014: the Motion Engine measured on the Director's new real recordings and
on one independent recording, an encrypted Co-op session, and a WebView2-based Shared Feed
player. **Gesture recognition is unchanged** from 0.13.0b1: none of the eleven experiments
improved the new data enough to adopt (all are kept as options, off by default).

### Added

- **Encrypted Doomscroll Together session (protocol 2):** the session runs over TLS 1.3. The
  certificate is bound to the invitation code through both authentication MACs, plain
  connections are refused, and a 0.14 Guest meeting an older Host is told to upgrade. Gaze
  sharing now also works on a plain private network (consent rules unchanged).
- **Shared Feed player in Microsoft Edge WebView2** (pywebview 6.2.1), in its own process and
  window: about 4 MB instead of about 300 MB for Qt WebEngine. It seeks when more than 0.6 s
  from the Host and never plays while minimized.
- **Motion evaluation tools:** `motion_eval_014.py` (prompt-based and time-aligned scoring,
  per-direction precision and recall with intervals, latency components, a guarded one-time
  independent evaluation), the stroke/return study, a learned-model check and alternative
  recognizers; an optional movement-history arbiter and pose / whole-hand / re-commit options
  (all off).
- Self-test unchanged; the packaged app can start the player process
  (`--shared-feed-player`).

### Fixed

- TLS 1.3 session tickets disabled: 3 of 40 sequential encrypted connects stalled until the
  timeout on Windows (now 200 of 200 connect).
- The gesture regression gate compared against the wrong recordings once new sessions existed
  (its glob added them); it now uses the four recordings its baselines were made on.

### Measured (see the Brief 014 report)

- Independent H013-01, default settings: 34/53 prompted gestures, 6 wrong direction, 0 true
  duplicates, 0 recognitions in 75 s of ordinary activity, decision p95 0.59 s. **The motion
  acceptance targets are not met.**

## [0.13.0b1] - beta (not released; Director validation pending)

Engineering Brief 013: Motion Engine 3.0 investigation, Shared Feed with the official
YouTube player (prototype), encrypted webcam media at 24 fps, the Normal Mode gaze fix and a
gaze feature flag. The motion acceptance targets are **not met** on the available
(development) data; no independent motion recording exists yet.

### Added

- **Motion-cycle memory for missed strokes:** a rejected outward finger stroke (too short,
  pose partly lost, too long) that reached half the distance with the pointing pose and the
  minimum speed opens a cycle, so its natural return is not a command; a deliberate reversal
  past its start still counts. Returns after such a stroke are explained as such.
- **Bounded personal calibration:** speed floor 1.8 palms/s and the two directions of an axis
  at most 1.2 x apart (distance floor unchanged at 0.5); saved settings are migrated once
  (settings version 6) with a notice "SWIPE CALIBRATION ADJUSTED".
- **Motion lab and evidence tools:** `motion_lab_013.py` (experiment ledger), 
  `motion_trace_013.py` (frame-level trace), `motion_features_013.py` (finger / hand feature
  comparison), camera mode probe; Brief 013 recording session (`record_gestures.py --session
  13`) with fast flicks, small ups that must not count, rhythm and whole-hand prompts.
- **Shared Feed prototype:** with the Host's agreement the session sends only the Short's id,
  paused state and position; the Guest plays it from YouTube in the official embedded player
  (Qt WebEngine, development runs; not in the package).
- **TLS 1.3 for Studio webcam media**, with the certificate bound to the session key; webcam
  media is then also allowed over a private local network. New dependency: cryptography 50.0.2
  (Apache-2.0 OR BSD-3-Clause).
- **Gaze feature flag:** `build.ps1 -PublicBuild` produces a build without screen gaze
  (nothing runs, nothing shown, calibration not read).
- **Normal Mode gaze:** gaze is mapped onto the Short in the browser window when the app is
  not the active window (extension 0.6.1 reports window geometry and zoom).

### Changed

- Studio webcam media: 24 frames per second target with an adaptive rate (8-24), redrawn as
  frames arrive (was 10, about 8.6 delivered).
- Gaze: eye-disagreement gate 0.18 -> 0.25 (21 % of the observations inside the Short were
  rejected on the Director's recording).
- The extension reports the playback position (Shared Feed).

### Not changed

- Gesture mappings, the open-palm Play / Pause fixes and all other recognition rules. The
  regression gate against the frozen 0.6.0b1 baselines is clean.

## [0.12.0b1] - beta (not released; Director validation pending)

Engineering Brief 012: Gaze Engine 2.0 from the Director's real recordings, a reliable
open-palm Play / Pause, the Doomscroll Studio workspace with mutual webcam sharing, and the
sliding theme toggle. Eye tracking stays passive. The motion engine's swipe recognition is
unchanged (regression gate clean); the open palm's stillness tolerance changed.

### Added

- **Gaze Engine 2.0** (`gaze/axis_model.py`): one calibrated ridge mapping per screen axis
  (horizontal: per-eye iris offsets; vertical: blink-score openness and the lid offset), richer
  inputs only when present and shown to help on the user's own calibration; eye details
  (iris against the eye corners, lid aperture, look-direction scores); a calibrated-range
  check; a 0.2 s blink hold-off; One Euro filtering. On the Director's recordings fixation
  error fell 19 / 34 / 45 % (the last on the untouched session); targets for thirds and
  ninths are not met (GAZE_BENCHMARK_012).
- **Calibration 2.0:** a 2 s lead-in, 13 shuffled dots, a corner counter instead of an
  instruction line, measured feedback (head movement, lighting, camera placement, insufficient
  samples), an accuracy map (target, estimate, spread), left-right / up-down errors and their
  direction, the right third, jitter and drift; a hint when the viewing position changed since
  calibration (never adapted silently).
- **Gaze research and recording tools:** `scripts/gaze_research_012.py` (estimators, filters,
  calibration strategies, live-engine replay, session-level splits),
  `scripts/evaluate_gaze_recording.py` (Brief 011 vs Engine 2.0), recorder protocol 2 (app
  camera format, Short viewport, vertical transitions, eye details, 1280-pixel comparison).
- **Doomscroll Studio:** the two-person workspace (you, shared Short, friend; activity bar;
  diagnostics), collapsible panels, one header; opt-in webcam sharing in both directions
  (camera, background removed, hand skeleton only) over an authenticated second channel, VPN or
  this computer only, one frame in flight, immediate withdrawal;
  `scripts/benchmark_studio_media.py`.
- **Sliding theme toggle** (Black - Gray - White) in the top bar and Settings; a prepared
  two-position Doomscroll / Watch switch (not shown).
- **Watch Studio / Dual Feed rules** as tested functions (queue permissions, gesture
  mappings, one feed per gesture); architecture documents.

### Changed

- **Open palm:** tolerates 0.35 palms of drift (the Director's resume attempts were cancelled at
  0.26-0.35); the toggle is decided from the newest known playback state and sent with it
  (extension protocol 4), so duplicates and delayed commands change nothing; refused during
  advertisements. **Extension 0.6.0: reload it.**
- Real YouTube test: the off-screen test browser no longer uses Chromium's window occlusion
  tracking (the cause of "page hidden mid-action").
- Scripts remove their temporary data folders when they end.

### Fixed

- A palm held through a short tracking loss toggled playback twice.
- In the recent-viewing heatmap mode a gaze trail continued onto the next Short.

### Not done / blocked

- Integrated Shared Feed: blocked (YouTube's terms do not allow retransmitting a Short; the
  embedded-player route needs further checks). Bidirectional Studio gaze depends on it.
- Long endurance runs B-F: not authorized. Two-computer Studio media: not tested.

## [0.11.0b1] - beta (not released; Director validation pending)

Engineering Brief 011: gaze intelligence, live heatmap, Doomscroll Together gaze and public
beta foundation. Eye tracking stays passive: nothing it produces can control anything. The
motion engine is unchanged from 0.10.0b1.

### Added

- **Screen gaze estimate** (`gaze/`): eye features with a quality gate, a calibrated
  physical-ray estimator (head angle + calibrated eyeball rotation, intersected with the
  screen), a fixation filter, and a state machine (off, calibration required, tracking, low
  quality, unavailable). Chosen over six other estimators on a synthetic benchmark because its
  error does not grow when the head moves, turns or sits further away.
- **Calibration** (Settings -> Eye tracking -> Calibrate): 9 dots plus a 3 s head sweep, about
  25 s; outlier removal; refused with a reason when too few observations are usable; stored per
  screen and camera and invalidated (with a message) when they change; *Delete calibration*.
- **Accuracy check**, separate from calibration: 12 other points and a 3 x 3 grid inside the
  Short, random order; per observation and fixation error, region accuracy, error relative to
  the Short, tracking availability.
- **On the Short:** gaze point (with an uncertainty disc), gaze trail (0.3-5 s), heatmap,
  point and heatmap; opacity; "Gaze: outside the video"; the point disappears without a usable
  estimate.
- **Heatmap:** time-weighted (frame-rate independent), blur from the measured accuracy, starts
  again with every verified new Short (the browser's video id, kept in memory as a salted
  hash) or covers the recent past (20 s half-life); *Reset heatmap*.
- **Doomscroll Together gaze sharing** (optional, both must switch it on, only over an
  encrypted private network such as Tailscale or on one computer): the guest's position on
  the Short travels to the host at most 10 times a second (two numbers, an inside flag, a Short
  counter); the host shows both markers and *Mine* / *My friend's* / *Combined* heatmaps
  (each person counts equally). The guest marks where the shared Short is on their screen.
  Display only; validated, rate-limited, dropped when stale or about another Short.
- **Director gaze tools:** `scripts/record_gaze.py` (guided 3-minute recording of eye feature
  numbers, never images; `recordings/gaze/`, never overwritten) and
  `scripts/evaluate_gaze_recording.py` (scores evaluation, corners, transitions, head movement
  with fixed eyes, blinks, looking away, return, distance).
- **Per-user Windows installer** in the release folder (`Install.cmd`): no administrator
  rights, Start Menu shortcut (optional desktop), an Apps entry for the user, upgrades keep
  settings; uninstaller keeps settings unless asked.
- Diagnostics -> Eye tracking: gaze state, update rate, calibration, video mapping, heatmap,
  friend's positions accepted and dropped by reason.
- Benchmarks and tools: `benchmark_gaze.py`, `benchmark_gaze_filters.py`, `gaze_simulator.py`,
  `benchmark_heatmap.py`, gaze scenarios in `benchmark_modes.py`, `gaze_endurance.py`,
  resumable `endurance_011.ps1`, `capture_gaze_011.py`.

### Changed

- The Brief 010 gaze accuracy check (`ui/gaze_check.py`, `wellbeing/gaze_calibration.py`,
  `scripts/evaluate_gaze_calibration.py`) is replaced by the calibration and accuracy check
  above.
- Settings -> Eye tracking is organized as Tracking, Where you look on the screen, On the
  Short, Doomscroll Together.

### Fixed

- A saved gaze view or gaze sharing did not start the face-landmark worker at launch.
- The calibration result box could not be closed with Esc or its close button.
- Test browsers left 30-75 MB browser packages in `%TEMP%` on every run (4.1 GB had
  accumulated); their temporary files now stay inside the throw-away profile.

### Security and privacy

- No gaze, heatmap or calibration data in the standard diagnostics export (tested).
- Gaze positions, trails and heatmaps are kept in memory only; the calibration file holds model
  numbers and aggregate figures only.

## [0.10.0b1] - beta (not released; Director validation pending)

Engineering Brief 010: final UI, product polish and release foundation. The motion engine is
unchanged from 0.9.0b1.

### Added

- **Cinema workspace.** The live YouTube Short sits in the centre (9:16, as large as fits),
  your camera and gesture control on the left, and **Your session** (you and your friend,
  Doomscroll Together, today, browser) on the right.
  - Your session collapses to a narrow strip without ending anything.
  - The three regions are resizable and the widths are remembered.
  - **Focus view** shows only the camera, the Short and gesture control.
  - Restore the default layout from Settings.
- **Black, White and Gray themes.** A segmented control sits next to Studio / Broadcast. Themes
  switch instantly (about 40 ms), are remembered, and never tint the camera image, the Short
  or the transparent Broadcast background.
- **Unified Settings.** One window with 11 pages (General, Appearance, Camera, Gestures, Eye
  tracking, Visual effects, Broadcast, Browser, Doomscroll Together, Analytics & Wrapped,
  Privacy & system). The quick controls, the overlay's Settings button and the tray open the
  right page.
- **Gesture feedback** under the camera: the recognized gesture, the requested action and,
  only after the browser confirmed it, the outcome.
- **Gaze accuracy check** (Settings -> Eye tracking): 18 targets, models fitted on calibration
  points and scored on different evaluation points. Only the aggregate numbers are kept;
  nothing is controlled.
- Diagnostics console: **Camera** and **Eye tracking** tabs (requested vs measured frame rate,
  frames, latency; face-landmark state, head pose, gaze estimate and quality).
- Doomscroll Together: your name and hosting port are remembered; a two-computer check
  procedure in the guide.
- Held-out recording identifiers (`record_gestures.py --holdout H010-01`), never used for
  tuning.
- Tools:
  - `capture_ui_010.py` and `capture_ui_010_sets.ps1` (screenshots);
  - `make_contact_sheet.py`;
  - `pause_probe.py` and stability-session options `--steady`, `--pause-probe`,
    `--stay-awake`, `--eye-overlay`;
  - `probe_driver_timestamps.py`;
  - `endurance_010.ps1`.

### Changed

- The Camera settings, Appearance, Broadcast settings, Face effects and Limits dialogs are now
  pages of Unified Settings; the More menu is gone. "Normal Mode" is called **Studio**.
- The Short is no longer hidden from a menu (the Now playing toggle is removed; stop the live
  preview instead).
- Report headings are in sentence case.
- The gesture history and the Practice dialog use theme colours.
- Detail panels of the diagnostics console refresh only while the console is open.
- Browser extension 0.5.1: before the first navigation after a Shorts page loads, it waits
  (at most 1 s) until the first Short has started playing. YouTube ignored earlier clicks:
  real YouTube end-to-end 25 of 32 runs before, 20 of 20 after.
  **Reload the extension after updating.**

### Fixed

- Narrow windows (1366 x 768 at 150 %): nothing is clipped. The console summary drops less
  important figures, the side panels shrink by default, and the console takes at most a
  third of the window.

## [0.9.0b1] - beta (not released; Director validation pending)

Engineering Brief 009: real-time pipeline investigation, motion-engine experiments, camera
analysis and passive eye intelligence. The UI is unchanged.

### Changed

- Downward swipes (previous Short) are decided sooner at well-sampled frame rates: a stroke
  that must stop inside the picture also counts as stopped once it has clearly slowed (below
  half its peak) while the hand runs at >= 22 fps; median decision delay 255 -> 192 ms
  (finger), 432 -> 367 ms (whole hand) on the development recordings; 15-20 fps unchanged.
- Camera bursts no longer lose frames: the capture-to-processing handoff holds two frames
  (real camera, Broadcast with every model: 39.5 -> 0.0 dropped frames per minute, +1.5-6 ms
  latency).
- Broadcast overlay and camera view no longer repaint in a loop while feedback fades
  (overlay paints halved; Broadcast CPU 6.1 -> 4.4 % with every option on, in replay).
- Display-only skeleton smoothing reacts faster (lag 3.5 -> 1.6 ms median).

### Added

- Optional **eye and gaze overlay**: eye outlines, iris centres and an estimated gaze
  direction per eye and combined, quality-gated (hidden when blinking or turned away). Display
  only - it never controls anything. More -> Show eye and gaze overlay, or Broadcast settings.
- Doomscroll Wrapped: optional "Eyes (estimated)" line with unknown time shown.
- Camera: the driver's own frame times are recorded alongside arrival times
  (`Frame.sample_ns`), for a later timing evaluation.
- Tools: full-application mode benchmark, camera mode probe, decision-delay analysis, display
  smoothing evaluation, gaze calibration evaluation (needs a person), rapid-repeat recording
  session, cross-mode recognition test.

## [0.8.0b1] - beta (not released; Director validation pending)

Engineering Brief 008: product redesign, live Shorts preview and Doomscroll Together.
Gesture recognition is unchanged from 0.6.0b1/0.7.0b1 (regression gate: no regression in the
five frozen configurations).

### Added

- **Now playing**: the Short playing in the browser, live in the app next to the webcam. Start
  it from the extension popup ("Show this Short in the app"); only that tab's video area is
  sent over loopback, without sound, and it disappears when the tab leaves Shorts. While the
  preview runs and the app is the active window, Shorts gestures go to that tab.
- **Doomscroll Together** (Co-op Lite) as a main feature: Host/Join dialogs, a copyable
  invitation, approve/decline/remove, who did the last shared action, reconnection after a
  dropped connection, plain-language errors, private networks only, expiring invitations,
  rate-limited guest requests.
- **Broadcast settings** dialog with Transparent background first, opened from More, the
  overlay's Settings button, its menu and the tray.
- Camera settings dialog (device, resolution, frame rate, mirror, camera-view layers).
- Collapsible Activity & diagnostics console (history, log, recognition, performance,
  browser/preview/Together details).

### Changed

- Normal Mode (formerly Developer Mode) redesigned: minimal top bar, camera and Now playing in
  the centre, Browser / Doomscroll Together / Today on the right, diagnostics at the bottom;
  no side tabs; new restrained theme; hand box and label off by default.
- Gesture control is a compact Off / Test / Live strip with Stop under the camera.
- Clown effect redesigned as makeup: red nose, red lip colour, light translucent feathered
  white base with adjustable strength; no wig, eye shapes or opaque mask.
- Browser extension 0.5.0 (protocol 3): new permissions `tabCapture` and `offscreen` (reload
  the extension once).
- Windows: the process also opts out of timer-resolution throttling while no window is visible
  (Background Mode).

## [0.7.0b1] - beta (not released; Director validation pending)

Engineering Brief 007: product experience and Broadcast Mode. Gesture recognition is
unchanged from 0.6.0b1 (protected by a regression gate; `docs/benchmarks/GESTURE_BENCHMARK_007.md`).

### Changed

- Status wording: the header says CAMERA ON/OFF (it said LIVE when only the camera was on); the
  control bar reads Gestures off / Gesture test / Live control / Stop control and
  "Browser: ..."; "no controller available" became "browser connection not available".
- Layout at 125-150 % display scaling: no clipped mode buttons, five side tabs (display options
  and system figures share one), a status bar that fits, and a Gesture settings dialog that fits
  a laptop screen (raw thresholds behind "Show advanced thresholds").
- Practice and rejection texts no longer assume a pointing finger.
- "Creator overlay" is called Broadcast Mode everywhere.

### Added

- Broadcast Mode: gesture-control status chip, session timer and counters (the counters layer
  was never filled), Position menu, recovery of an overlay saved off every screen, display-only
  skeleton smoothing.
- Transparent background keeps low-confidence clothing enclosed by the person.
- Getting started window (first start and Help); extension folder copy button; broadcast and
  extension guides.
- Tools: recognition baselines and `benchmark_motion.py --baseline`, `capture_screenshots.py`,
  `experiment_mask_refinement.py`, stability sessions in Broadcast/Background Mode with optional
  models and mode cycling.

## [0.6.0b1] - beta (not released; Director validation pending)

Engineering Brief 006: pose-independent motion recognition. Evidence:
`docs/benchmarks/GESTURE_BENCHMARK_006.md`.

### Fixed

- Fast swipes were cancelled when MediaPipe briefly detected the blurred hand twice; in the
  Director's downward finger swipes the finger extensions then fired as swipes up.
- A hand lost for a moment and re-found elsewhere could be read as a swipe.

### Changed

- Swipes work with any hand shape (default): a pointing hand is measured at the fingertip as
  before, every other shape at the centre of the hand after a brief pause; the shape may change
  during the movement. "Pointing finger only" remains available. 0.5 settings move to it once
  with a notice; the open-palm experiment is removed from the settings.
- Practice accepts the asked direction with any hand shape; Practice and Quick Calibration
  offer "Pointing finger" or "Whole hand, any shape".

### Added

- The video shows the measured trajectory of the movement; Copy diagnostics reports frame
  timing, frames with a control hand and ignored duplicate detections.
- `scripts/benchmark_motion.py` (development / held-out rows, wrong-direction and duplicate
  counts, synthetic degradations).

## [0.5.0b1] - beta (not released; Director validation pending)

Engineering Brief 005: motion-first gesture recognition. Evidence:
`docs/benchmarks/GESTURE_BENCHMARK_005.md`.

### Fixed

- Quick Calibration could raise the swipe distance far too much when a swipe was held before a
  slow return (the Director's profile: 1.34 instead of 0.8 hand lengths and a higher speed;
  recorded finger flicks 8/8 -> 0/8). Profiles from 0.4 are repaired once with a notice.
- Lowering a pointing hand out of the picture could be read as a downward swipe.
- A fist swipe's own return could suppress the next fist swipe (found by new scenario tests
  before release).

### Added

- One motion engine for finger, fist and (experimental) open-palm swipes; fist swipes follow
  the palm centre and are activated by a fist held still for a moment. "Swipe with": index
  finger (default), finger or fist, fist only (both experimental). One physical swipe gives one
  action; returns are suppressed across detectors.
- Practice and Quick Calibration for finger or fist swipes; per-direction personal distances
  and a fist distance.
- The video shows the measured stroke (start, arrow, travel against the needed distance,
  detector, phase); recognized gestures name their detector.
- Meaningful gesture rejections are stored locally (no images) and included in the
  diagnostics export.
- Recorder session 5 (about 3 minutes per hand) for the open questions; strategy comparison,
  motion-reference analysis and semi-synthetic fist evaluation tools.

### Changed

- A finger stroke whose palm moves with the fingertip is confirmed at once even if blur makes
  the finger look curled.
- Boundary refusals ("already at the first Short") say that the gesture was recognized.

## [0.4.0b1] - beta (not released; Director validation pending)

Engineering Brief 004: beta stabilization of gesture recognition and browser reliability,
driven by the Director's real-world test. Evidence: `docs/benchmarks/GESTURE_BENCHMARK_004.md`.

### Fixed

- "Previous Short" at the first Short of a feed clicked a button YouTube hides without
  disabling it and failed after 3 s (all five failures of the Director's test); it is now
  refused at once ("already at the first Short").
- A gesture right after a navigation was refused with "no YouTube Shorts tab is active" or
  "the active Short changed" while the page switched Shorts; the page state is now re-reported
  at once and the dispatcher waits briefly (at most 1.2 s, one attempt) for a changing or
  loading Short. The Shorts session no longer ends and restarts around every navigation.
- Horizontal movements came out in the opposite direction: a newly tracked hand had to be
  still for 0.2 s, so in continuous motion the recognizer armed at the end of a stroke and
  confirmed the return (recorded sweeps 0/12 -> 9/12).
- Downward finger flicks were rejected because the curling finger reads as a fist (1/4 -> 4/4
  on the recordings); relaxing a pointing finger is still not a swipe.
- The stop pose's stillness check failed on small, jittering hands far from the camera.
- The evaluator's mirrored replay did not swap handedness labels.

### Changed

- Moving the finger up now shows the next Short (down: previous). Settings with the old
  default are migrated once with a notice; customised mappings are kept.
- Half-heart: the other fingers may curve with the index; hold 0.6 -> 0.5 s.
- Under a named preset the thresholds follow the current preset values; presets are shown as
  Relaxed / Balanced / Precise, plus Personal (calibration) and Custom.
- A gesture made while the previous action is still running waits for it (one at most,
  expires after 2.5 s) instead of being refused.
- Extension 0.4.0 (no new permissions).

### Added

- Structured rejection reasons with measured and required values, plain-language
  explanations, live recognizer state, positioning and low-frame-rate hints, and the final
  browser result on the video.
- Gesture Practice and Quick Calibration (personal swipe distances, half-heart template, stop
  tilt; bounded, reversible, derived numbers only).
- "Copy diagnostics": recognition and browser decisions without personal data; optional
  landmark-only recording of a practice session.
- Recorder session 4 (Brief 004, per hand) and an ordinary-use negatives session; evaluator
  strategy switches, semi-synthetic horizontal swipes, calibration simulation, classifier and
  filtering experiments.

## [0.3.0rc1] - release candidate (not released; Director acceptance pending)

### Added

- Four-direction index-finger swipes (one recognizer, either hand, diagonals rejected,
  settle-based return-movement suppression) and the single-hand half-heart like gesture.
- Browser tab navigation (next/previous tab of the focused window, no wrap-around, no new
  extension permissions); protocol version 2, extension 0.3.0.
- Content Creator Mode (always-on-top, non-activating overlay for OBS) with optional
  transparent background from local person segmentation; Background Mode (tray); visual
  customization; all modes share one runtime.
- Scrolling session accounting, Daily Activity Report, Gesture Performance Report, Doomscroll
  Index, optional Reality Checks, limits, break reminders and a reversible gesture-scrolling
  pause.
- Progressive Clown Transformation (procedural AR makeup from face landmarks) and optional
  passive eye analytics with calibration and a Visual Behavior Report.
- Doomscroll Wrapped (daily, session and co-op 1080x1920 PNG cards).
- Minimal two-person Co-op Doomscroll over a private network (authenticated, host-approved,
  shared next/previous/pause only).
- UI stall monitor with handler, GC and worker attribution; `--self-test`; Windows packaging
  with PyInstaller; recorder session 3 and per-gesture benchmark reports.

### Changed

- Gesture names and defaults (Brief 003): thumbs up and open-hand sweeps replaced; academic
  application switching removed. Settings files are migrated (with a backup) and version 0.2
  statistics are kept.

### Fixed

- ~13 ms UI-thread block every second from system-wide thread enumeration.
- False opposite swipe from a multi-part, overshooting return movement (HIGH preset).
- Reading a fresh statistics database reported an error until the first event.
- Two timing races in tests (browser reconnect, queued panel update).

## [0.2.0.dev0]


### Added

- Gesture recognition engine: pointing-hand swipes up/down, open-hand sweeps left/right,
  thumbs up and stop pose, with explicit lifecycles, return-movement suppression, cooldowns,
  control-hand selection and ambiguity suspension; thresholds calibrated on labeled recordings.
- Control modes (Tracking only, Gesture test, Live control), action dispatcher with stale-event
  rejection and one-action-at-a-time execution, emergency disable (button, Esc, Ctrl+Alt+D).
- YouTube Shorts control through a Manifest V3 companion extension and a loopback WebSocket
  bridge (origin pinning, pairing code, strict schema): next, previous, like (never unlike),
  pause/resume, each confirmed from page state.
- Local analytics (SQLite) with daily statistics, opt-out and clear.
- UI: control bar, gesture panel, gesture history, YouTube and statistics panels, gesture
  settings dialog with presets, on-video gesture feedback; settings persisted per user.
- Tools: guided gesture recording and replay evaluation; browser fixture and live-site tests.

### Fixed

- Bridge server thread error on shutdown (Windows), stale browser tab state after navigation,
  actions sent before the video loaded, clipped side-panel values, temporary file left by a
  failed settings write, unbounded bridge connections.

## 0.1.0.dev0

### Added

- Project foundation: `src/` package layout, pinned reproducible dependencies, MIT license,
  Windows setup/run/test scripts, GitHub Actions CI (format, lint, hardware-independent tests).
- Webcam acquisition with OpenCV (Media Foundation by default), resolution selection,
  user-initiated camera scan, graceful handling of unavailable, busy and disconnected cameras.
- Real-time hand tracking with the MediaPipe Hand Landmarker (VIDEO mode): up to two hands,
  21 landmarks each, handedness with score, one-time verified model download.
- Threaded pipeline with a latest-frame mailbox that drops stale frames instead of queuing.
- Motion engine: fingertip and palm displacement, velocity (px/s and palm lengths/s),
  8-way direction, time-constant smoothing, stationary hysteresis, loss/reacquisition handling,
  track association for two hands, motion trails.
- Desktop UI (PySide6 Widgets): live view with aligned skeleton, landmarks, bounding boxes,
  labels, trails and velocity arrows; tracking and motion panels; overlay toggles; mirror
  preview; diagnostics bar with measured FPS, latency, drops, CPU and memory; activity log.
- Opt-out of Windows execution-speed power throttling (`--allow-power-throttling` to keep it).
- Benchmark and GUI stability-session scripts with JSON reports.
- Documentation: architecture, decisions, engineering conventions, third-party notices,
  roadmap, project status, manual verification checklist, Integration Audit 001.
