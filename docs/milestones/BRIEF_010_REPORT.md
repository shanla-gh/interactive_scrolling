# Brief 010 report - Final UI, product polish and release foundation (0.10.0b1)

**Decision: PARTIALLY READY - SPECIFIC VISUAL, PERFORMANCE OR PHYSICAL VERIFICATION REQUIRED**

The status labels used below: *Implemented*, *Automatically verified*, *Visually inspected*,
*Human verification pending*, *Hardware verification pending*, *Blocked*, *Rejected after
experimentation*, *Unresolved*.

## 1. Executive summary

* **Studio window:** now a cinema workspace.
  * The live Short is in the centre.
  * The camera and gesture control are on the left, with an always-visible emergency stop.
  * A collapsible **Your session** panel is on the right.
  * Regions are resizable, Focus view is available, and **Black / White / Gray** themes switch
    in about 40 ms.
* **Settings:** every feature option is in one **Unified Settings** window (11 pages).
* **Gesture feedback:** shows the outcome only after the browser confirmed it.
* **Diagnostics:** the console is purely technical (new Camera and Eye tracking tabs).
* **Real YouTube:** a first-navigation failure was found and fixed (25/32 -> 20/20).
* **Motion engine:** unchanged, gate clean.
* **Long sessions:** a 60-minute live-preview session had no stalls. The other five long
  scenarios were stopped by the environment for low memory.
* **Still open:** the Director's visual acceptance, real gaze accuracy, independent
  recognition data, the endurance re-run and two computers.

## 2. Initial repository state

`75262d9`, 0.9.0b1, clean tree. Baseline:
* full suite: 773 passed, 6 skipped (exit 0);
* gate: no regression in all five configurations;
* 12 "before" screenshots of the Brief 009 UI in three configurations.

## 3. Milestone and checkpoint tracker

| Milestone | Status |
|---|---|
| M54 cinema workspace (54.1–54.4) | Implemented, automatically verified, visually inspected (7 configurations); 2560 × 1440 not tested |
| M55 expandable session panel (55.1–55.4) | Implemented, automatically verified; animation deliberately not added (55.4) |
| M56 three themes (56.1–56.8) | Implemented, automatically verified (contrast, switching, persistence), visually inspected |
| M57 Unified Settings (57.1–57.8) | Implemented, automatically verified |
| M58 resizable workspace, Focus view (58.1–58.3) | Implemented, automatically verified, visually inspected |
| M59 design system (59.1–59.5) | Implemented, visually inspected; contrast test |
| M60 animations, feedback, states (60.1–60.4) | Implemented; performance gate measured |
| M61 diagnostics console (61.1–61.4) | Implemented, automatically verified |
| M62 passive eye tracking (62.1–62.6) | Accuracy check implemented and verified with synthetic input; real accuracy: human verification pending; gaze point and heatmap: blocked (no accuracy evidence) |
| M63 motion engine validation (63.1–63.8) | Baseline frozen; held-out IDs prepared; one candidate rejected; driver timestamps measured; human recordings pending |
| M64 long-session reliability (64.1–64.5) | Instrumentation implemented; 1 of 6 scenarios run (60 min, clean); 5 not run (environment); browser reliability fixed |
| M65 product-wide polish (65.1–65.7) | Implemented; OBS Window Capture, Chrome, monitors, two computers: verification pending |
| Integration Audit 012 | Technical pass; long-session evidence partial |

## 4. Final Cinema Workspace architecture

A three-pane `QSplitter` sits under a top bar:
* camera and gesture control on the left, with Stop pinned below the scrolling part;
* the 9:16 Short in the centre, as large as fits, with one status line and Focus view;
* Your session on the right, or a 40 px strip when collapsed.

The diagnostics console is at the bottom. Default side widths shrink on narrow windows; dragged
widths persist. See `docs/architecture/UI_ARCHITECTURE.md`.

## 5. Before-and-after UI comparison

* **Before (Brief 009):**
  * the camera was the large element and the Short a side column;
  * the top bar held Camera settings, Normal / Broadcast and More (11 entries);
  * options lived in five separate dialogs.
* **After:**
  * the Short is the centre;
  * the camera is a supporting panel;
  * the top bar holds the theme, Studio / Broadcast, Settings and the camera;
  * one Settings window replaces the five dialogs.

Screenshots: `before\` vs `final\main\` (section 43).

## 6. Left camera and gesture panel

The panel holds:
* the camera at its natural aspect (no cropping), a hand-in-view state and session time;
* Off / Test / Live;
* feedback (gesture, action, verified outcome);
* Open: Practice, Gestures, Camera (Settings pages);
* Show: Skeleton, Vectors, Eyes;
* **Stop gesture control**, pinned and always visible.

## 7. Expandable session panel

* **Contents:** you and your friend, Doomscroll Together (Host / Join / Let them in / Remove /
  Leave / End), the latest shared action with attribution, Today, and a compact browser and
  preview state.
* **Collapsing:** hides widgets only; tests prove the session and the preview continue.
* **Collapsed strip:** status dot and participant count.
* **Persistence:** the state is remembered across restarts, theme changes and mode changes.

## 8. Media resizing behaviour

* **Splitter:** the two handles resize the camera panel and Your session.
* **Camera:** keeps its aspect.
* **Short:** keeps 9:16 and grows into released space only while the height allows; it is
  never stretched.
* **Persistence:** widths are saved after 400 ms; Restore the default layout is in Settings.

## 9. Focus View

A layout preference, not a mode:
* it hides Your session, the console, session time and secondary gesture rows;
* Off / Test / Live, feedback, Stop, the camera and the Short stay;
* it is remembered, and Exit focus view is in the same place.

## 10. Black theme

Refined dark neutral surfaces (#101113 / #191b1e / #222529), text 16.9:1, red raised to
#ef6a62 for the stop button.

## 11. White theme

Fully designed light theme (#f6f7f8 background, white surfaces). Green and amber were darkened
for small text (#17774a, #8a5700). Tooltips are dark; selection is a light green tint.

## 12. Gray theme

A distinct mid-gray (#41454a / #50545a / #5c6167) with lighter accents (#7fd8a6 green,
#ffa69e red). Background contrast between themes is at least 1.8:1, so Gray is not a lighter
Black.

## 13. Runtime theme switching

* **Per-window styling:** 28–33 ms for the theme call, 37–48 ms with events. The first
  switch takes 201 ms; Settings takes about 100 ms in its own turn.
* **Rejected approach:** an application-wide stylesheet (373–386 ms).
* **Nothing else changes:** the camera, models, gesture mode and settings, preview, Together,
  console and panels stay as they are (tested).

## 14. Theme persistence

* **Storage:** `appearance.theme`, applied at start (tested).
* **Synchronization:** the top bar and the Appearance page stay synchronized.

## 15. Unified Settings architecture

* **Pages:** 11, with one authoritative store.
* **Applying:** changes apply immediately, except gesture recognition (Apply / Revert /
  Restore defaults, validated together).
* **Camera:** the request applies on the next start and the page says so.
* **Freshness:** pages re-read settings when shown, so shortcuts and pages agree.

See `docs/architecture/SETTINGS.md`.

## 16. Configuration migration

* **0.9.0b1 files:** load with Black, Your session expanded, default widths and Focus view
  off. Existing choices such as console state and Broadcast options are kept.
* **`show_now_playing`:** removed and ignored when read.
* **Invalid values:** fall back individually with a warning (5 parametrized tests).
* **New section:** `together` (name, port).

## 17. Typography and component system

* **Fonts:** Segoe UI Variable Text 10 pt, with monospace only for diagnostics and the
  invitation code.
* **Casing:** sentence case throughout.
* **Components:** primary, secondary, destructive, flat, link, segmented, layer toggle,
  inputs, sliders, check boxes, menus, tabs, tables and scroll bars.
* **Style:** no gradients, glows or shadows.

## 18. Animation and feedback improvements

* **Panels:** no panel animation (stable immediate transitions).
* **Gesture feedback block:**
  * the gesture and the action show at once;
  * the outcome waits for the browser, then shows Successful / Not done / Failed / Not
    confirmed in a semantic colour with text.
* **Camera banner:** smaller and elided in the small view.
* **Fade:** uses the bounded 40 ms timer from Brief 009 (no repaint loop).

## 19. Empty states and interaction quality

* **States covered:** camera off, starting or error; no hand in view; browser not connected
  (with the next step); live preview off or paused; Together states; optional tracking
  unavailable (pages say why).
* **Bugs fixed:** an empty error label that left a gap, a misleading focus ring, and
  uppercase report headings.

## 20. Accessibility and scaling results

* **Contrast:** readable text is at least 4.5:1 in every theme (enforced by a test); disabled
  text is 3.0–3.4:1.
* **Never colour alone:** critical states also have text.
* **Keyboard:** full Tab navigation with a visible focus colour.
* **Scaling:** checked at 1366 × 768 (100 / 125 / 150 %) and 1920 × 1080 (100 / 125 / 150 /
  175 %) by emulation.
* **Not tested:** 2560 × 1440 (larger than the development screen).

## 21. Diagnostics improvements

* **Collapsed:** a summary line of figures in priority order.
* **Expanded tabs:** Activity, Recognition, Camera (requested vs delivered, frames, latency),
  Performance, Eye tracking (worker state and timing, head pose, gaze estimate and quality,
  calibration, last accuracy check), and Browser and Together.
* **No hidden refresh:** detail panels do not update while hidden (tested).
* **Copy diagnostics:** redaction unchanged.

## 22. Passive eye tracking results

The overlay is unchanged (quality-gated, display only). It works in Studio and Broadcast and
can be toggled from the camera panel or Settings. Estimates are described as estimates.
Eye analytics are unchanged: estimated screen-facing, looking-away and unknown time, blinks,
coverage, with no attention or health claims.

## 23. Gaze calibration and accuracy evidence

* **Implemented:** Settings -> Eye tracking -> Measure gaze accuracy (18 targets, about 40 s,
  using the app's own face worker).
* **Models:** affine 9-point, affine 5-point and quadratic. Each is fitted on calibration
  samples only and scored only on 8 different evaluation points, plus drift.
* **Reported:** pixel and diagonal error, 3 × 3 region accuracy, coverage and unknown
  samples. Only aggregates are kept.
* **Verified with synthetic input only.** **Real accuracy: human verification pending; no
  measurement exists.**

## 24. Crosshair and heatmap implementation decision

**Blocked:** no accuracy evidence exists. The criterion for reconsidering a display-only
region indicator is documented in EYE_TRACKING.md. It may never control anything.

## 25. Motion regression results

* **Engine source:** unchanged since 75262d9.
* **Gate:** no regression in all five configurations at the start, after the UI checkpoint and
  at the end.
* **Replay:** recognition is identical in all 10 scenarios.

## 26. False-positive investigation

* **Changes:** none. There is no new data, and the Brief 009 analysis stands (11 / 249 s any
  shape, 6 finger only, development data).
* **Not done:** no threshold changes and no classifier, which would mean training on the
  evaluation data.
* **Held-out ordinary-activity recording:** H010-05 is prepared.

## 27. Fast and repeated gesture findings

Not measured: no rapid-repeat recording exists (H010-03 is prepared). The engine is
unchanged.

## 28. Low-FPS findings

* **Wrong-direction events at 15 fps:** finger down 3, finger up 3, fist down 3. They
  concentrate in two segments of the 2026-11-26 recording and in the session-5 fist rows.
* **Candidate "partial-stroke return suppression": rejected after experimentation.**
  * At 0.6 and 0.75 it had no effect.
  * At 0.5 it regressed a finger reversal.
  * At 0.4 it lost a reversal.
  * It was reverted.
* **Mechanism narrowed:** the outward stroke is apparently never started as a stroke at
  15 fps. **Unresolved.**

## 29. Driver timestamp investigation

* **Media Foundation:** driver interval standard deviation 1.0 ms, 0 discontinuities, 98 %
  usable. Arrival-time standard deviation is 11.7 ms, with 107 bursts per minute; arrival
  trails the driver time by 13 ms (median) and 43 ms (p95).
* **DirectShow:** no driver times; arrival standard deviation 4.8 ms, no bursts.
* **Not adopted:** no labelled recording has both clocks, so recognition keeps arrival times.
  The H010 recordings will have both.

## 30. Frame-buffer measurements

The two-frame buffer is unchanged.
* **60-minute real-camera run:** 0 frames dropped; capture-to-result latency 10.3 / 11.0 /
  11.2 / 11.7 ms; no unbounded queue.
* **Replay:** 0 drops in all 10 scenarios.

## 31. Long-session stall investigation

* **Instrumentation added:**
  * watchdog self-lateness;
  * an independent machine pause probe;
  * wall times and preview-paint timing;
  * steady mode and a stay-awake option.
* **Run A (60 min, Studio + real live preview, automation detached):** no stalls during the
  hour (three at start-up and shutdown), worst heartbeat 135 ms, no machine pauses, no memory
  growth.
* **Runs B–F:** not run. Claude Code stopped the queue for low system memory, and I did not
  restart it without your approval.
* **Brief 009 stalls:** a probable harness cause, **not confirmed**. The two runs differ in
  two variables, and scenario B would separate them. **Unresolved.**

## 32. Browser reliability results

| Test | Result |
|---|---|
| Fixture suite × 10 | 210/210 |
| Previously flaky test alone × 10 | 10/10 |
| Real YouTube before the fix | 25/32 |
| Real YouTube after extension 0.5.1 | 20/20 |
| Real-preview capture | 30 fps, decode 1.3 ms; Next Short from the app succeeded |

Root cause of the YouTube failures: the first click came before the first Short's playback
advanced.

## 33. Broadcast and creator workflow

* **Unchanged:**
  * the overlay, positioning, resizing and click-through;
  * the transparent background, skeleton, trails, eye vectors and clown;
  * the session timer and emergency disable.
* **Settings:** the overlay's Settings opens the Broadcast page, which also has Open
  Broadcast now.
* **Themes:** do not affect the transparent overlay (it paints its own media chrome).
* **OBS:** Display Capture works (Brief 008 test). Window Capture with the Windows 10 method:
  **hardware verification pending**; no OBS configuration was changed.

## 34. Clown and segmentation

* **Effect:** unchanged and re-rendered — no artificial hair, red nose, lips, translucent white
  makeup, natural face.
* **Without a mask:** with no valid segmentation mask the camera image is hidden instead of
  showing the room.
* **Real-person segmentation quality:** human verification pending.

## 35. Doomscroll Wrapped

* **Report and export:** unchanged (daily and session scope, navigation counts, likes,
  Doomscroll Index, optional eye line, unknown time, 1080 × 1920 export).
* **Report dialog:** themed; the recap keeps its own look.

## 36. Co-op regression and physical verification status

* **Automated:** all Co-op suites pass, and the loopback host/guest flow was rendered (host
  waiting, request, connected, collapsed, guest).
* **New preferences:** the name and port pre-fill the Host and Join dialogs.
* **Two computers:** **hardware verification pending**; the procedure is in the guide.

## 37. Compatibility testing

* **Tested:**
  * Edge (fixture and real YouTube);
  * Windows scaling 100–175 % (emulated);
  * window sizes down to the minimum;
  * start-up and shutdown;
  * tray restore;
  * packaging (same machine).
* **Not tested:** Chrome, multiple monitors, other cameras, 2560 × 1440, OBS Window Capture
  (Windows 10 method).

## 38. Before-and-after performance

Replay, Brief 009 → Brief 010:

| Measurement | Before | After |
|---|---|---|
| Recognition median | about 10 ms | about 10 ms |
| p99 | 17.6–21.6 ms | 17.3–21.9 ms |
| Studio CPU | 3.15 % | 2.45 % |
| Studio + preview CPU | 3.85 % | 3.08 % |
| Broadcast, everything | 4.44 % | 4.20 % |
| Theme switch | - | 37–48 ms |

## 39. Endurance results

| Run | Duration | Result |
|---|---|---|
| A | 3,600.6 s | 30.1 fps throughout; 105,793 preview frames; 0 mid-run stalls; 0 drops; 395 → 362 MB memory; CPU 4.0 % mean; clean shutdown in 0.32 s |
| B–F | - | not run |

## 40. Exact test totals

* **Full suite, final runs 2 and 3:** 849 passed, 0 failed, 6 skipped each. Final run 1 had
  848 (before the last test was added). Exit 0 every time.
* **Hardware:** 5/5.
* **Browser fixture:** 210/210.
* **Real YouTube:** 20/20.
* **Gate:** 5/5 configurations clean.
* **Lint and formatting:** clean.
* **Packaged self-test:** PASS.

## 41. All unexpected failures and their resolutions

| Failure | Resolution |
|---|---|
| Real YouTube first navigation (7 of 32) | fixed in the extension |
| Theme stall 380 ms | per-window styling |
| Feedback block empty | wiring fixed |
| Stop button could scroll out of view | pinned; test |
| Contrast below 4.5:1 | tokens; test |
| Narrow-window clipping (5 defects) | fixed |
| Gray "selected" at 4.47:1 | fixed |
| Test regex matched an ID selector | test fixed |
| Gesture page test assumed synchronous engine settings | test checks the saved settings instead (the engine applies on its own thread) |
| Detail-panel test expected hidden updates | test expands the console (intentional behaviour change) |
| Endurance B–F stopped for low memory | not restarted (needs approval) |
| First 75 s benchmark contaminated by concurrent experiments | re-run quietly |
| Build failed once in the shell host | rebuilt through PowerShell |
| Heredoc escape breakage | caught by lint |
| Settings texts overstated OBS and Chrome support | corrected |

## 42. Integration Audit 012 findings

Technical pass; long-session evidence partial. Open risks: the Director's acceptance, real
data and physical checks (`docs/audits/INTEGRATION_AUDIT_012.md`).

## 43. Exact screenshot and contact-sheet paths

All under `E:\interactive_scrolling\screenshots\brief010\` (local, not committed; demonstration
material only):

| What | Path |
|---|---|
| Original Brief 009 UI | `before\1366x768_100\`, `before\1920x1080_125\`, `before\1920x1080_150\` |
| **Contact sheet** (3 themes × expanded / collapsed / Settings) | `final\contact_sheet.png` |
| Black / White / Gray, expanded and collapsed | `final\main\01_<theme>_expanded.png`, `01_<theme>_collapsed.png` |
| Appearance page per theme | `final\main\01_<theme>_settings_appearance.png` |
| Live control feedback | `final\main\02_live_control_feedback.png` |
| Resized regions / Focus view | `final\main\03_resized_regions.png` / `04_focus_view.png` |
| Diagnostics collapsed / expanded (6 tabs) | `final\main\05_diagnostics_collapsed.png`, `05_diagnostics_0_activity.png` … `05_diagnostics_5_browser.png` |
| Camera off + browser not connected / browser disconnected | `final\main\06_camera_off_browser_disconnected.png` / `07_browser_disconnected.png` |
| Unified Settings, all 11 pages | `final\main\08_settings_00_general.png` … `08_settings_10_privacy.png` |
| Host flow, join request, guest, connected, connected collapsed | `final\main\09_together_1_host_waiting.png` … `09_together_6_guest_connected.png` |
| Broadcast / Transparent background | `final\main\10_broadcast.png` / `11_broadcast_transparent.png` |
| Daily report / Wrapped preview / tray | `final\main\12_daily_report.png` / `13_wrapped_preview.png` / `14_tray_menu.png` |
| **Actual live Shorts preview** (real Edge, real YouTube) | `final\live_preview\live_preview_normal_mode.png` (and after next, left Shorts, stopped, console) |
| Natural clown transformation (canonical synthetic face) | `final\clown\clown_contact_sheet.png`, `clown_stage0-3.png` |
| Gaze overlay (synthetic face) | `final\gaze\gaze_straight.png`, `gaze_eyes_left.png`, `gaze_head_turned.png`, `gaze_up.png`, `gaze_blink.png` |
| 1366 × 768, 1920 × 1080, 125 / 150 / 175 %, smallest window | `final\compat\<config>\` (`black_expanded.png`, `*_collapsed.png`, `focus_view.png`, `console_expanded.png`, `settings_gestures.png`, `minimum_window.png`, …) |

## 44. Git, push and CI status

* **Commits:** on `main` since 75262d9, listed in PROJECT_STATUS.md.
* **Identity:** the owner's configured Git identity, with no AI trailers.
* **Push:** normal, no force-push.
* **Version:** 0.10.0b1, no tag. CI status is in the delivery message.

## 45. Remaining limitations

* the Director's visual acceptance;
* real gaze accuracy;
* independent recognition data (95 % targets unmeasured);
* repeated gestures;
* 15 fps wrong-direction events;
* false positives unchanged;
* endurance B–F;
* the Brief 009 stall cause not confirmed;
* two computers;
* OBS Window Capture (Windows 10 method);
* Chrome;
* multiple monitors;
* 2560 × 1440;
* camera limited to 30 fps;
* unsigned build.

## 46. Exact PowerShell update commands

```powershell
cd E:\interactive_scrolling
git pull
.venv\Scripts\python.exe -m pip install --no-deps -e .
scripts\run.ps1
```

## 47. Browser extension reload requirements

**Yes.** The extension changed to 0.5.1. Open `edge://extensions` and press **Reload** on
Interactive Scrolling; the pairing is kept.

## 48. Director acceptance checklist

`docs/milestones/BRIEF_010_VALIDATION.md`, about 30 minutes:
1. Update and reload the extension.
2. Workspace: the Short in the centre, resizing, collapse, Focus view, small windows.
3. The three themes, switching and restart.
4. Settings: 11 pages and the quick links.
5. Gesture feedback and Stop.
6. Broadcast, Transparent background and Background Mode.
7. Optional: the gaze accuracy check (twice).
8. Optional: H010 held-out recordings.
9. Optional: two computers.
10. Approve a re-run of the endurance scenarios B–F.
