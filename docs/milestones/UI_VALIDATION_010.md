# UI validation - Brief 010

Evidence for the cinema workspace, the three themes and Unified Settings. Screenshots are real
renders of the application window with **demonstration material only**:
* a drawn synthetic camera scene with a scripted hand (no person, no webcam image);
* a drawn 9:16 "Synthetic Short" pushed through the real preview feed (labelled on the
  picture as not YouTube content);
* a stub browser status.

Real-browser preview screenshots come from `scripts/capture_live_preview.py`. Screenshots are
local (`screenshots/` is not committed).

## Visual review passes

| Pass | What was rendered | Defects found | Fixed |
|---|---|---|---|
| 1 | three themes, expanded / collapsed, Settings, camera off (1536 × 824 at 125 %) | a click left a focus ring on a segment that looked like a second selection; an empty error label left a gap in Doomscroll Together; the Settings footer wrapped; quick controls indented; a big "—" for an empty session time; **theme switch blocked the UI for 380 ms** | segments take keyboard focus only; error label hidden when empty; footer no-wrap; quick controls as links with an "Open" caption; session time 0:00; per-window theme styling (37–48 ms) |
| 2 | full set: live control, resized regions, Focus view, diagnostics tabs, all 11 Settings pages, Doomscroll Together flow, Broadcast, report, Wrapped, tray | the feedback block never showed the gesture (records were not passed to it); the outcome banner overflowed the small camera view; blank spin-box arrows; uppercase report headings | records shown with the verified outcome; banner smaller and elided; spin boxes without arrow buttons; sentence-case headings |
| 3 | compatibility sets (7 configurations) | 1366 × 768 at 150 %: console summary clipped, status line under the Short clipped, side panels kept full width (small Short), the Short's status line overlapped it with the console expanded, a letterbox under the camera (minimum heights) | summary drops figures by priority; elided status line; responsive default widths; console at most a third of the window; lower minimum sizes |
| 4 | contrast check of every theme | White green / amber text and white-on-green below 4.5:1, Gray red 4.4:1, Black red on the stop button 4.2:1, informative hints in the disabled colour (2.3:1 in White); gesture history and Practice used neon overlay colours on themed surfaces | tokens adjusted, `text_subtle` for hints, unit test enforcing contrast; history and Practice use theme tokens |
| 5 (final, integrated) | full set (43 shots), 7 compatibility sets (98 shots), contact sheet, real-browser preview | the first theme segment started with keyboard focus (a ring that looked like a second selection); on short windows (1920 x 1080 at 175 %) the emergency stop could scroll partly out of view; the Eye tracking page shot showed the unavailable state (no face worker in the tool) | no control starts focused; Stop pinned below the scrolling part of the left panel (regression test); stub face worker in the tool. Re-rendered and inspected: no remaining defect found |

## Sizes and scaling

The development display is 1920 × 1080 at 125 %. `QT_SCALE_FACTOR` emulates other scalings;
sizes are logical window sizes with the taskbar subtracted (`scripts/capture_ui_010_sets.ps1`).

| Configuration | Window (logical) | Result |
|---|---|---|
| 1366 × 768, 100 % | 1366 × 728 | no clipping, no overlap |
| 1366 × 768, 125 % | 1093 × 582 | no clipping; left panel scrolls vertically |
| 1366 × 768, 150 % | 910 × 480 (minimum 860 × 480) | after passes 3 and 5: no clipping; the camera panel and Your session scroll vertically, Stop stays pinned and visible; console summary drops lower-priority figures |
| 1920 × 1080, 100 / 125 / 150 / 175 % | 1920 × 1040 / 1536 × 824 / 1280 × 688 / 1097 × 590 | no clipping, no overlap |
| 2560 × 1440 | - | **not tested**: the development screen is 1920 × 1080, and emulating a larger screen than the physical one is not representative |
| Minimized / restored, smallest window | minimum 860 x 480 | rendered in every compatibility set (`minimum_window.png`); a maximized window is the 100 % sizes above |

Emulated scaling uses the real Qt layout and fonts but not a physically smaller screen. The
Settings window sizes itself to the available screen area, which emulation cannot shrink.
Checking it on a real small laptop is part of the Director's validation.

## Theme switching

| Measurement | Result |
|---|---|
| Application-wide stylesheet (first implementation) | 373–386 ms per switch (850 widgets): a UI stall, rejected |
| Per-window styling (adopted) | 28–33 ms for the theme call, 37–48 ms including event processing; first switch after start 201 ms |
| Settings window restyle when visible | about 100 ms, in its own event-loop turn |
| State kept across switches | camera, models, gesture mode and settings, preview, Doomscroll Together, console and panel state (`test_runtime_theme_switch_touches_nothing_else`) |

## Accessibility

* **Contrast:** for each theme, `tests/unit/test_theme.py` enforces at least 4.5:1 for all
  readable text roles (THEMES.md lists the values).
* **Never colour alone:** critical state is always also text: "Gestures control YouTube"
  (Live), "Camera error", "Browser not connected", Off / Test / Live labels, outcome words.
* **Keyboard:**
  * every control is reachable with Tab;
  * focus is visible in the theme's focus colour;
  * Esc stops gesture control in the main window; Ctrl+Alt+D works everywhere.
* **Sizes:** controls are at least about 28 logical px high; the emergency stop is a full-width
  button that is never hidden, including in Focus view.

## Changed test expectations (intentional)

| Test | Before | After | Why |
|---|---|---|---|
| `test_top_bar_holds_only_the_essentials` | Camera settings, Normal, Broadcast, More, Start | Black, White, Gray, Studio, Broadcast, Settings, Start | approved top bar |
| `test_camera_settings_frame_rate_is_requested` | camera dialog | Settings, Camera page via the quick control | Unified Settings |
| `test_hiding_now_playing_...` | Now playing could be hidden from More | replaced by `test_session_panel_collapses_without_ending_the_session` | the Short is the centre and is no longer hidden from a menu |
| Broadcast settings tests | `_dialogs["broadcast"]` | Settings, Broadcast page | Unified Settings |
| `test_broadcast_settings_reachable_from_more_menu_and_tray` | More menu and tray | tray and the overlay | no More menu |
| `test_live_frames_update_view_and_panels` | detail panels updated while the console was collapsed | the test expands the console | detail panels no longer refresh while hidden (CP 61.3) |
| `test_mode_consistency` "normal_console_no_preview" | hid Now playing | collapses Your session | same intent: a different Studio layout |
| `test_gaze_calibration_fit_recovers_a_known_mapping` | imported the script | imports `wellbeing/gaze_calibration.py` | the fitting moved into a shared module |

No test was removed to obtain a pass.

## Screenshot index

The final paths are listed in the Brief 010 report, section 43.
