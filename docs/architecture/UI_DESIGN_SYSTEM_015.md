# UI design system and UI/UX 2.0 status: Brief 015 (M134)

Status: **partial.** The design-system foundation, searchable Settings, Diagnostics 2.0,
Reduced Motion, an accessibility audit and a multi-DPI review with fixes are done. The full
visual redesign the brief describes (CP 134.1–134.5: the new main layout, compact
interaction controls with progressive disclosure, Settings consolidated into about six
categories) is **not done**, and is the main reason this brief recommends Brief 015.2.
This document records what exists, so the redesign can build on it rather than replace it.

## 1. Tokens (`ui/theme.py`)

One `Tokens` set per theme. The approved three-position capsule (Black / Gray / White,
Brief 012) is preserved. Every widget colour comes from these names; no widget hard-codes
a theme colour. The one exception is the deliberate red of the research REC sign.

| Token | Role |
|---|---|
| `bg`, `surface`, `surface_alt`, `raised` | background, panels, secondary surfaces (console, side panels), elevated controls |
| `text`, `text_muted`, `text_subtle`, `text_disabled` | text hierarchy |
| `border`, `divider` | outlines and separators |
| `accent`, `on_accent` | the product green; text on it |
| `success`, `warning`, `danger` (+ `danger_bg`, `danger_border`) | status |
| `hover`, `selected`, `focus` | interaction states |
| `tooltip_bg`, `tooltip_text`, `selection` | tooltips, text selection |
| `media_bg` | behind letterboxed media; always dark |

**Contrast against the background**, computed with the WCAG formula and checked by
`tests/unit/test_theme.py`:

| Theme | text | text_muted | text_subtle | accent | danger | focus | on_accent on accent |
|---|---|---|---|---|---|---|---|
| Black | 16.9 | 7.5 | 5.6 | 8.5 | 6.2 | 7.8 | 8.1 |
| Gray | 8.6 | 6.4 | 5.5 | 5.6 | 5.2 | 5.5 | 9.3 |
| White | 15.0 | 5.4 | 4.9 | 5.2 | 5.2 | 4.2 | 5.6 |

All text tokens are at or above 4.5:1. The focus ring is at or above 3:1 (non-text
contrast).

**Typography and shape.** The system UI font (Segoe UI on Windows), page titles 13 pt
semibold, section titles semibold, hints in `text_muted` / `text_subtle`. Radii are 5 px on
controls and list items and larger on cards. Status is always given as text, with colour
only as a second signal: "Camera on", "REC research 3:12", "You: speaking". Colour alone
never carries status.

## 2. Components in use

| Component | Where |
|---|---|
| `Card` (panels with key–value rows) | `ui/panels.py`, Together, YouTube, recognition panels |
| `SegmentedControl` | presentation mode, Off / Test / Live |
| Sliding three-position toggle | theme capsule (`ui/sliding_toggle.py`); follows Reduced Motion |
| `Page` / `section` / `form` / `hint` | every Settings page (`ui/settings_window.py`) |
| Settings search | `ui/settings_search.py` (Brief 015) |
| Status pill and dots | camera state, browser state, participants |
| `DiagnosticsConsole` | three observation tabs (Brief 015) |
| `VoicePanel` | compact voice controls (Brief 015) |
| Empty states | "Your browser is not connected. Set up ...", "Not in a session", "Not recording." |

**Prepared for Computer Vision Evolution (CP 134.9).**

* Diagnostics › Tracking is the place for motion confidence, gesture lifecycle,
  return / reset state and hand identity. It already shows the pose, phase, candidates and
  rejection with its measured and required values.
* The research recording status (the REC sign, and the Settings section with frames,
  dropped frames and fps) and the annotation tool exist.
* Camera quality shows on Settings › Camera ("Measured: N fps delivered (requested M)").
* No future gesture or algorithm is shown as working. Circles and double fists appear only
  as annotation labels in the research tools.

## 3. Brief 015 changes

| Change | Brief item | Evidence |
|---|---|---|
| Searchable Settings: every result opens its page, scrolls to, focuses and outlines the control; hidden controls are never offered | CP 134.6 | `test_settings_search.py`, `screenshots/brief015/settings_search_*.png` |
| Diagnostics: 6 tabs → Tracking / Performance / System & Logs; no configuration controls inside (tested) | CP 134.7 | `test_diagnostics_tabs.py`, `diagnostics_*.png` |
| Reduced Motion: follows Windows' animation effects setting | CP 134.8 | `test_theme.py` |
| Accessibility audit: every control has an accessible name (two fixed); every control takes keyboard focus | CP 134.8 | audit run in this brief, see §4 |
| Diagnostics strip text clipped at every scale (height fixed before the theme's padding applied): fixed | CP 134.10 | `review/main_*_1280x720@*.png` |
| Browser page showed the extension setup steps twice: fixed | CP 134.10 | `settings_search_opened.png` (before) |
| Compact voice controls in the Together panel; speed control under the Short; research REC sign | CP 134.5 | screenshots `voice_panel_connected.png`, `research_rec_sign.png` |

## 4. Review and measurements

**Visual review.** `scripts/ui_review_015.py` rendered the main window and Settings in three
themes:

* 1280×720 logical at 100 %, 125 % and 150 % (150 % is a 1920×1080 screen at Windows'
  common scaling);
* 1920×1050 at 100 %.

24 images are in `screenshots/brief015/review/`. Findings:

* the clipped Diagnostics strip (fixed);
* at 150 % the Settings page list needs scrolling (acceptable; the search reaches every
  page);
* at 1280×720 the left panel scrolls to reach Show Skeleton / Vectors / Eyes (acceptable).

No overlap, no distortion of the Short (letterboxed, not stretched), and the emergency
controls are visible in every capture. The window's minimum size is 846×488 logical.

**Accessibility.** Through the Qt accessibility interface:

* every button, combo box, slider and text field in the main window and Settings exposes
  a name;
* the remaining unnamed objects are internal sub-widgets (the editor inside a spin box,
  the clear button of the search field, a table's corner button), named through their
  parent;
* no control refuses keyboard focus.

A screen-reader session (Narrator) was **not** performed.

**UI performance** (`scripts/ui_performance_015.py`, synthetic camera, this computer,
`reports/b15/ui_performance.json`):

| Operation | Median | Max |
|---|---|---|
| imports / window construction / first paint | 422 / 552 / 91 ms | |
| theme switch | 183 ms | 194 ms |
| Diagnostics open / close | 16 / 10 ms | 17 / 10 ms |
| resize | 14 ms | 66 ms |
| Settings first open | 139 ms | |
| Settings search (typing a query) | 11 ms | 125 ms (first, builds the index) |
| UI stalls recorded during all of these | none | |
| frames processed: idle / during back-to-back UI operations | 51.3 / 45.4 per second | |

A theme switch restyles the whole application (183 ms). It is a deliberate, rare action, but
it is the slowest UI operation, and the redesign should restyle only what changes. The frame
pipeline runs on its own threads. UI work slowed processing by about 12 % while operations
ran continuously; ordinary use does not do that.

## 5. Not done (for Brief 015.2)

1. **The redesigned main layout** (CP 134.3, 134.4): the content-first composition with
   collapsible participant panels and previous/next previews, and the remote camera on the
   right. It is the same in solo and multiplayer.
2. **Compact interaction controls with progressive disclosure** (CP 134.5): one control
   strip for microphone, speaker, Auto Scroll, speed, refresh and effects, with details in
   Settings.
3. **Settings consolidated into fewer categories** (CP 134.6). The proposal, by implemented
   function:
   * General (startup, privacy, data, research recording);
   * Appearance (themes, layout, effects);
   * Camera & Tracking (camera, hand, gaze, calibration);
   * Gestures & Playback (mappings, sensitivity, speed);
   * Together & Audio (session, voice, Shared Feed);
   * Advanced (browser, broadcast, performance, diagnostics export).

   Search already removes most of the cost of the current eleven pages.
4. **A Narrator pass**, and a review at 175 % / 200 % and on a real 1366×768 laptop panel.
5. **Iconography**: there is none yet beyond text and dots. A consistent icon set (own
   drawings, not Apple's SF Symbols) belongs with the redesign.

## 6. Brief 015.2: UI/UX 2.0 (M150)

### What changed

| Change | Evidence |
|---|---|
| **Settings 2.0**: eleven pages consolidated into six categories (General, Appearance, Camera & Tracking, Gestures & Playback, Together & Audio, Advanced). Each section opens in its category; search spans all of them. | `test_normal_mode_ui.py`, `test_settings_search.py` |
| **Workspace navigation**: Doomscroll / Watch tabs on the left of the top bar. Display preferences (theme, Studio / Broadcast) stay on the right. Found in review: the first version, a knob capsule, looked like the theme capsule beside it. | `test_icons_and_tabs.py`, `test_normal_mode_ui.py` |
| **Own icon set**: vector line icons on a 24-unit grid, theme-coloured, rendered at 2×. Used for Auto Scroll, Refresh, Focus view, the microphone, the workspaces and Watch transport. No platform or third-party icons. | `ui/icons.py`, `test_icons_and_tabs.py` |
| **Control strip** under the Short: speed, Auto Scroll, Refresh, Mute / Unmute (only while the microphone is on; turning it on keeps its confirmation in the Together panel), Focus view. Details stay in Settings. | screenshots |
| **Previous / next previews**: strips of the neighbouring Shorts' last-seen frames, opacity 0.55. A neighbour is shown only if it was really seen. | `test_feed_history.py` |
| **Watch Studio** layout: a Now playing card with transport controls (Play / pause primary), then the queue. | `test_watch_window.py` |
| **Responsive rows** (`ui/responsive.py`): when the top bar or the strip does not fit, they compact in steps. The version goes first, then buttons become icon-only, then the product name goes. Words are never cut. | `test_icons_and_tabs.py` |
| **Window minimum** 806 × 476 logical (Brief 015: 846 × 488). The centre stack follows the page on show. | `ui_review_0152.py` |
| **Accessibility test**: every control in the main window and Settings has a spoken name through Qt's accessibility interface, including icon-only buttons, and none refuses keyboard focus. It found one unnamed control (camera share mode) and fixed it. | `test_accessibility.py` |

### Review (`scripts/ui_review_0152.py`)

Coverage: the main window, Watch, Diagnostics and Settings, in Black, Gray and White, at six
settings:

* 1920×1040 and 1366×728 at 100 %;
* 1536×824 at 125 %;
* 1280×688 at 150 %;
* 1097×590 at 175 %;
* 960×510 at 200 %.

That is 72 renders. Each visible button and label is also checked for text cut horizontally
or squeezed vertically.

Defects found and fixed:

1. 175 / 200 %: words cut in the top bar and the strip.
2. The window minimum (1056 px) was wider than a 1920 px screen at 200 %.
3. 200 %: Watch squeezed vertically (the Now playing card lost its content). It now scrolls.
4. The "browser not connected" message overflowed the Short frame in short windows. Its font
   now shrinks until it fits.
5. In icon-only rows, the one-refresh-at-a-time guard read the (now empty) text.

After the fixes, no cut text remains in any render.

Remaining, judged acceptable:

* In short windows the left column scrolls, and its viewport edge can cut a row (as in
  Brief 015).
* A few containers report less height than their hint while their inner scroll areas absorb it.

### Performance (`reports/b152/ui_performance.json`, synthetic camera, this computer)

| Operation | Brief 015 | Brief 015.2 |
|---|---|---|
| imports / construction / first paint | 422 / 552 / 91 ms | 419 / 228 / 78 ms |
| theme switch (median) | 183 ms | 203 ms (icons are repainted) |
| Diagnostics open / close | 16 / 10 ms | 21 / 14 ms |
| resize (median / max) | 14 / 66 ms | 15 / 30 ms |
| Settings first open / search | 139 / 11 ms | 142 / 11 ms |
| UI stalls during operations | none | none |
| frames processed: idle / during back-to-back UI operations | 51.3 / 45.4 per s | 52.4 / 45.0 per s |

Diagnostics updates stop while it is collapsed (Brief 015, unchanged).

### CVE 1.0 preparation (what exists; nothing is presented as delivered)

* **Gesture actions come from one registry.** `actions/registry.py` (target, mappable,
  shareable, effect trigger) and the workspace routing in `watch/routing.py` are the single
  place where a future gesture gets an action. The mapping settings list only mappable
  actions of implemented recognizers. Circle and Double Fist exist only as research labels,
  never as settings.
* **The action outcome bus** (`ActionOutcome`) already drives effects and Auto Scroll. A new
  engine's confirmed gestures would reach the same consumers.
* **Not done on purpose:**
  * no "Engine" selector;
  * no placeholder for unimplemented gestures;
  * no renamed modules.

  The brief forbids presenting CVE 1.0 before it exists.

### Not done

* A Narrator session.
* A real 1366×768 panel: the review emulates it with Qt's scale factor.
* Watch queue titles and thumbnails, which would need a metadata source; ids are shown.
