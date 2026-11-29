# UI modes, transparent background, clown and eye analytics

## Studio Mode layout

Since Brief 010 the Studio window (formerly Normal Mode) is the cinema workspace: the live
Short in the centre, the camera and gesture control on the left, a collapsible Your session
panel on the right, and diagnostics at the bottom. See
[UI_ARCHITECTURE.md](UI_ARCHITECTURE.md), [THEMES.md](THEMES.md) and [SETTINGS.md](SETTINGS.md).
The Brief 008 layout (camera-centred, More menu, separate settings dialogs) is described in
the git history of this file. Internal names are unchanged: Studio = `ui_mode "developer"`,
Broadcast = `"creator"`, Background = `"background"`. Screenshots: `scripts/capture_ui_010.py`
and `scripts/capture_ui_010_sets.ps1`.

## Presentation modes (M5)

| Mode | What is shown | Code |
|---|---|---|
| Normal (formerly Developer) | the layout above | `ui/main_window.py` |
| Broadcast | Frameless always-on-top overlay: camera, skeleton, optional trails/vectors, last gesture, action outcome, gesture-control chip, optional session timer/counters, optional transparent background; move, resize (16:9), opacity, layers; **Broadcast settings** dialog (Brief 008) opened from More, the overlay's *Settings* button (shown while the mouse is over the overlay), its right-click menu and the tray; double-click returns to Normal Mode | `ui/creator_overlay.py`, `ui/broadcast_settings.py` |
| Background | Windows hidden; the tray icon stays visible in every mode | `ui/tray.py` |

* All modes are views of one runtime: switching never starts a second camera, dispatcher or
  bridge, never resets statistics or pairing and leaves no threads behind
  (`tests/integration/test_ui_modes.py`). Execution safety (Off / Test / Live control) is
  independent of the presentation mode; Ctrl+Alt+D works in every mode.
* Focus: the overlay is a `Tool` window with `WindowDoesNotAcceptFocus`,
  `WA_ShowWithoutActivating` and, on Windows, `WS_EX_NOACTIVATE`; clicking or dragging it keeps
  the browser as the active window.
* Tray colours: grey camera off, green tracking only, amber gesture test, red live control.
  Menu: status, start/stop camera, disable control, Normal / Broadcast / Background Mode,
  Broadcast settings, quit.

## Transparent background (CP 5.3)

* Model: MediaPipe Selfie Segmenter (landscape, 144x256 input, 250 KB, Apache-2.0), run on a
  320-pixel-wide copy at up to 15 FPS in its own worker, only while the transparent overlay is
  visible. The hand tracker always receives the original frame; the worker gets a read-only
  view after tracking.
* Compositing: person confidence -> soft alpha ramp (0.35-0.75) -> temporal average (weight
  0.5) -> alpha channel of the overlay's own downscaled copy. Masks older than 0.5 s or from
  another camera session are refused; then the camera image is hidden and a notice shown, so
  the room is never revealed unexpectedly.
* Observed on the reference photo: face, hair, hands and arms kept; a light sweater against a
  dark wall was partly faded (model confidence), which is a known limitation of this
  lightweight model in some lighting.

## Progressive Clown Transformation (M7)

* Face landmarks: MediaPipe Face Landmarker (478 points incl. irises, blendshapes, head pose),
  640-pixel-wide copy, up to 15 FPS, worker enabled only while the clown or eye analytics are on.
* Stages from the **active time of the current scrolling session** (REPORTING.md), thresholds
  configurable (default 10 / 20 / 30 min); *Preview stage* shows a stage at any time. The stage
  grows as the session continues and returns to 0 when the session ends.
* **Brief 008 redesign - makeup, not a mask.** Stage 1: red nose on the nose tip. Stage 2: red
  lip colour multiplied onto the lips (their light and texture stay visible; an open mouth
  stays open). Stage 3: light white base, translucent (strength 10-70 %, default 35 %,
  *Broadcast settings -> White makeup*), feathered in 10 layers towards the face outline and
  towards the eyes, eyebrows and lips, which stay uncovered. Removed: curly orange wig, white
  eye diamonds, blue outlines, painted smile, black brows, rosy cheeks, opaque base. The
  person's own hair is never covered.
* Rendering: procedural QPainter artwork anchored to landmarks of the current frame, landmark
  smoothing (60 ms, display only), fade in/out, hidden 0.25 s after the face is lost. Drawn in
  Normal and Broadcast Mode, on top of the transparent background. Nothing is captured or
  saved. Previews on a synthetic face built from MediaPipe's canonical face mesh:
  `scripts/render_clown_stages.py` (no real person; real-person appearance needs the Director).

## Passive eye analytics (M8)

* States: facing the screen (head within 25 deg yaw / 20 deg pitch and irises within 0.12 of
  the baseline), looking away (beyond 1.6 times those limits), unknown (no face, ambiguous,
  eyes closed longer than 0.5 s, gaps over 0.5 s). Unknown is never counted as away; the three
  durations always add up to the analysed time.
* Blinks: blink blendshapes (closed > 0.5) lasting <= 0.5 s; reported as unavailable when the
  sampling rate is below 10 Hz.
* Calibration (optional, *Calibrate...*): 3 s looking at the screen centre; baseline = mean head
  angles and iris offset; refused if head variation > 4 deg or iris variation > 0.04 or fewer
  than 20 samples. Without calibration the baseline is "straight ahead". Whether calibration
  improves the estimate could only be checked with synthetic faces here (it shifts the
  baseline as intended); a real comparison needs the Director (checklist section 5). A
  multi-point regression was deliberately not built: a webcam cannot support precise gaze
  coordinates and the brief asks for unknown rather than invented precision.
* Storage: daily totals only (`eye_stats` table: screen, away, unknown seconds, blinks, longest
  screen period), flushed every 60 s; no landmarks, images or per-frame data. Never used to
  execute actions or enforce limits.

## Measured cost (CP 5.3 / 7.3, headless benchmark, 60 s each, 1280x720, same machine)

See [INTEGRATION_AUDIT_005.md](../audits/INTEGRATION_AUDIT_005.md) for the table.
