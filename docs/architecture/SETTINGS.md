# Unified Settings (Brief 010)

One window (`ui/settings_window.py`, `SettingsWindow`) holds every feature option, with a page
list on the left. The main window keeps only time-critical controls:
* the camera;
* Off / Test / Live and the emergency stop;
* the theme and Studio / Broadcast;
* Host / Join / Leave / End in Your session.

Quick controls open the matching page:

| Quick control | Page |
|---|---|
| Open: Gestures | Gestures |
| Open: Camera | Camera |
| Browser: Setup and pairing | Browser |
| Broadcast overlay: Settings button and menu | Broadcast |
| Tray: Broadcast settings... | Broadcast |
| Daily report: Limits and reminders... | Analytics & Wrapped |

## Pages

| Page | Contents |
|---|---|
| General | show the getting started guide at start, open it; run in the background now; emergency stop shortcuts; version |
| Appearance | Black / White / Gray (same as the top bar); Your session panel shown, diagnostics expanded, Focus view, restore the default layout; gesture feedback on the camera image |
| Camera | device and Scan, resolution, requested frame rate, measured frame rate (live); mirroring; how requested and measured frame rates differ |
| Gestures | sensitivity preset, control hand, swipe with (any hand shape / pointing finger only), advanced thresholds (collapsed), gestures and actions; Apply / Revert / Restore defaults; Practice and calibrate |
| Eye tracking | eye and gaze overlay; eye analytics; screen-facing calibration (3 s); why a screen gaze point and heatmap are not available; privacy |
| Visual effects | hand tracking layers on the camera image; skeleton colour and sizes, trail length; progressive clown transformation (on/off, makeup strength, stage times, stage preview); link to Transparent background |
| Broadcast | transparent background; layers on the overlay (incl. session timer, eye overlay, clown); opacity, size, position; Open Broadcast now; capture advice for OBS |
| Browser | connection state and pairing code (show, copy); one-time setup; copy the extension folder path; live preview instructions; Stop the live preview; tab behaviour |
| Doomscroll Together | your name and the port when you host (defaults of the Host and Join dialogs); network and safety rules; Show Your session |
| Analytics & Wrapped | keep local statistics; Daily report, Wrapped today / this session; Doomscroll Index explanation; limits and reminders; restore default limits |
| Privacy & system | what stays on the computer; data folder (open), delete all statistics (with confirmation); Copy diagnostics; version and power-throttling note |

No speculative options were added; every control changes something that exists. A reduced-
animation switch was not added because panels already open and close without animation.

## One authoritative source

* **Single store:** every page reads from and writes to `ControlServices.user_settings`,
  persisted by `SettingsStore` (`settings.json`, atomic write). There is no second settings
  file and no copy in the window.
* **Apply-now pages:** a change is applied and saved at once through the window
  (`apply_appearance`, `apply_effects`, `apply_creator`, `apply_together`, `set_theme`,
  `set_eye_overlay`, `set_analytics_enabled`, ...).
* **Gesture page uses Apply:** its options are validated together, and changing them while
  typing would retune recognition mid-edit.
* **Camera changes:** device, resolution and frame rate apply when the camera next starts;
  the page says so and the fields are locked while the camera runs.
* **Hand layers:** live in `AppSettings.overlay` (this session) as before.
* **Always current:** a page re-reads the settings each time it is shown, and `refresh()`
  re-reads the visible page after a shortcut changed something. Examples are the theme in
  the top bar, layer toggles under the camera, and the overlay's menu. Options shown in two
  places (clown and eye overlay on Visual effects / Eye tracking and on Broadcast) are one
  setting.
* **Validation:**
  * dataclass `__post_init__` checks reject invalid values, for example a decreasing set of
    clown stage times or a malformed Together name;
  * the page shows why and keeps the stored value;
  * the gesture form validates before Apply.

## New stored options and migration

| Option | Section | Default | Migration from 0.9.0b1 |
|---|---|---|---|
| `theme` | appearance | `black` | missing → Black (the existing look) |
| `session_panel_expanded` | appearance | `true` | missing → expanded |
| `left_panel_width`, `session_panel_width` | appearance | `0` (responsive default) | missing → default |
| `focus_view` | appearance | `false` | missing → off |
| `player_name`, `host_port` | together (new section) | `""` (Player 1), 47816 | missing → defaults |
| `show_now_playing` | appearance | removed | ignored when read: the Short is now the centre of the window and cannot be hidden from a menu (stop the live preview instead) |

* **Invalid values:** an invalid stored value (an unknown theme, a negative width, a port
  below 1024, a 40-character name) falls back to its default with a logged warning; the
  other options of the section are kept.
* **Tests:**
  * `test_settings_store.py` (migration, round trip, invalid values);
  * `test_normal_mode_ui.py` (pages, persistence across a restart, theme at start, Together
    preferences).
* **Reset:**
  * Appearance has "Restore the default layout";
  * Gestures has Restore defaults;
  * Analytics has "Restore default limits".

  There is no global reset: it would also discard the browser pairing code and the personal
  calibration.

## Removed dialogs

The Camera settings, Appearance, Broadcast settings, Face effects and Limits dialogs were
replaced by Settings pages; their options are unchanged. The Gesture settings form is
embedded as the Gestures page (`GestureSettingsDialog(embedded=True)`); the dialog form
remains for tests and tools. Host, Join, the daily report, Practice, eye calibration and
Wrapped remain dialogs because they are tasks, not settings.
