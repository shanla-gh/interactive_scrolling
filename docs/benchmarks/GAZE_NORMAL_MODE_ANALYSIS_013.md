# Gaze in Normal Mode (half-screen browser) — Brief 013, M99

## Report

In Normal Mode (YouTube Shorts in a browser window on one half of the screen, the app on the
other), the gaze point and heatmap did not work on the Short.

## Root cause

`GazeController` mapped every gaze estimate onto **the app's own Short preview** only. In
Normal Mode the Short the person watches is in the browser, a different window at a
different place on the screen, so every point was "outside the video". The heatmap stayed
empty, and the status said the person was looking away.

A second gap: the app had no geometry for the browser. The extension reported the video's
rectangle in page (CSS) pixels, but not where the page is on the screen or its zoom.

## Fix (commit c0fc824, extension 0.6.1)

1. The extension reports its window geometry with each state message: `screenX/Y`, outer and
   inner size, and `devicePixelRatio`. It already sent the video rectangle.
2. `gaze/mapping.py::browser_video_rect` converts the rectangle to Qt logical screen pixels:
   zoom = page device-pixel ratio ÷ screen device-pixel ratio. The browser border and the
   toolbar height are derived from the outer and inner sizes. The conversion is exact at 100 %
   and 125 % zoom in the tests.
3. Mapping target: the **app preview** when the app is the active window and shows the Short.
   Otherwise the **browser's Short**. Otherwise none (diagnostics count each case).
4. The heatmap follows the browser's Short (salted hash of the id, as for the preview) and
   needs no live preview.
5. Nothing is drawn over the browser or the YouTube player. Status text: "Gaze: on the Short in
   the browser".

## Evidence

| Check | Kind | Result |
|---|---|---|
| `tests/integration/test_gaze_normal_mode.py::…half_screen…` | synthetic geometry (half-screen browser at 125 % scaling) | passes; **fails on the previous code** (every point outside, empty heatmap) |
| Rectangle conversion at 100 % and 125 % zoom | synthetic | exact |
| Protocol parsing, implausible zoom rejected | unit | passes |
| Diagnostics count "mapped to none" | integration | passes |
| `tests/browser/test_extension_end_to_end.py::test_the_page_reports_where_the_short_is_on_the_screen` | real Chromium with the extension, fixture page | passes |
| The Director in Normal Mode with real gaze | human | **pending** (extension reload to 0.6.1 needed) |

The accuracy of the gaze estimate itself is unchanged by this fix. See `GAZE_BENCHMARK_013.md`.

## Gaze feature flag (CP 100.5, commit ff70f1b)

`interactive_scrolling.product.gaze_available()`: environment `INTERACTIVE_SCROLLING_GAZE`
(0/1) overrides; otherwise `product_flags.json` next to the executable (or the package);
default on (development).

`scripts\build.ps1 -PublicBuild` writes `{"gaze": false}`. Without gaze:

* the gaze engine and gaze face inference do not run (`GazeController.wanted` is False);
* the saved gaze calibration is not read;
* calibration and the accuracy check refuse;
* the Settings sections "Where you look on the screen", "On the Short" and "Doomscroll
  Together" (gaze sharing) are hidden, with a one-line note;
* the Studio gaze switch is hidden;
* gaze-sharing consent stays off on both sides. The Co-op protocol is unchanged, so a build
  without gaze stays compatible with one that has it.

Eye analytics and the eye overlay ("Tracking" section) stay, because they predate screen gaze.
Tests: `tests/integration/test_gaze_feature_flag.py` (3 tests).
