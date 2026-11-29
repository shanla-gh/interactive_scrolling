# Theme system: Black, White and Gray (Brief 010)

All application chrome is built from one set of semantic tokens (`ui/theme.py`, `Tokens`). The
Qt stylesheet is generated from the active token set. Self-painted widgets (the camera view's
empty state, the Short area, the console texts) read `theme.tokens()` at paint time.

## Rules

* **Media pixels are never themed.** The camera image, the Short and the Broadcast overlay's
  transparent background are drawn as they are. Graphics drawn *on* media (skeleton, motion
  arrows, gesture banners, clown makeup, eye arrows) keep their fixed palette
  (`visualization/palette.py`) so they read on any video.
* **Letterboxing:** the area around letterboxed media (`media_bg`) stays dark in every theme,
  so video edges look the same.
* **Semantic colours:**
  * green: on / success;
  * amber: warning or unavailable;
  * red: stop, error, destructive actions;
  * neutral: everything else.
* **Never colour alone:** critical states also have a text label ("Gestures control YouTube",
  "Camera error", "Browser not connected").
* **Accent:** the product green is used for the primary action and checked boxes only, not as
  decoration.
* **Restraint:** no gradients, glows, shadows or glassmorphism; 5–6 px radii; thin
  separators instead of cards.

## Tokens

| Token | Black | White | Gray |
|---|---|---|---|
| `bg` | `#101113` | `#f6f7f8` | `#41454a` |
| `surface` | `#16181b` | `#ffffff` | `#50545a` |
| `surface_alt` | `#191b1e` | `#eceef0` | `#4a4e54` |
| `raised` | `#222529` | `#ffffff` | `#5c6167` |
| `text` | `#f1f2f4` | `#202124` | `#f1f2f4` |
| `text_muted` | `#a0a4aa` | `#62666d` | `#d0d3d7` |
| `text_subtle` | `#878c93` | `#686c73` | `#c0c4c9` |
| `text_disabled` | `#62676e` | `#868a91` | `#959aa1` |
| `border` | `#303338` | `#d8dce0` | `#656a70` |
| `divider` | `#26292d` | `#e3e6e9` | `#5a5f65` |
| `accent` | `#4cc38a` | `#17774a` | `#7fd8a6` |
| `on_accent` | `#0c1a12` | `#ffffff` | `#12261b` |
| `success` | `#4cc38a` | `#17774a` | `#7fd8a6` |
| `warning` | `#d9a43b` | `#8a5700` | `#f2c46a` |
| `danger` | `#ef6a62` | `#c62828` | `#ffa69e` |
| `danger_bg` | `#3a1c1c` | `#fdecec` | `#5a3d3d` |
| `danger_border` | `#7a2e2b` | `#e8b4b4` | `#9a5b57` |
| `hover` | `#2a2d32` | `#eef0f2` | `#62676d` |
| `selected` | `#2c3036` | `#e3e7ea` | `#646a70` |
| `focus` | `#6aa8ff` | `#1a73e8` | `#9cc7ff` |
| `tooltip_bg` | `#222529` | `#202124` | `#2c2f33` |
| `tooltip_text` | `#f1f2f4` | `#f6f7f8` | `#f1f2f4` |
| `selection` | `#1f4a35` | `#cfe9dc` | `#3f6a55` |
| `media_bg` | `#0b0c0d` | `#1b1c1e` | `#2b2e32` |

The palettes started from the Director's suggested values and were adjusted after rendered
review and a contrast check:
* White's green and amber were darkened for small text;
* each theme got a `text_subtle` for small hints;
* the reds were raised;
* Gray's selected surface was darkened.

`tests/unit/test_theme.py` enforces the following:

| Pair | Minimum | Black | White | Gray |
|---|---|---|---|---|
| text on background | 7:1 | 16.9 | 15.0 | 8.6 |
| muted text on background | 4.5:1 | 7.5 | 5.4 | 6.4 |
| subtle (hint) text on background | 4.5:1 | 5.6 | 4.9 | 5.5 |
| success / warning / danger text on background | 4.5:1 | ≥ 6.2 | ≥ 5.1 | ≥ 5.1 |
| danger text on the stop button | 4.5:1 | 5.1 | 4.9 | 5.2 |
| text on the accent button | 4.5:1 | 8.1 | 5.6 | 9.3 |
| disabled text | 2.9:1 (disabled controls are exempt from WCAG; kept readable) | 3.3 | 3.2 | 3.4 |
| focus ring on background | 3:1 | 7.8 | 4.2 | 5.5 |

The test also checks that each theme's stylesheet uses only that theme's colours (no stray
hard-coded values).

## Runtime switching

`theme.set_theme(app, name, first=window)`:

1. Sets the application palette (cheap: tooltips and standard dialogs follow it).
2. Restyles the main window at once. Its child widgets and child dialogs follow through Qt's
   stylesheet cascade.
3. Restyles every other visible registered window (Settings, the Broadcast overlay, the tray
   menu) in a later event-loop turn.
4. Restyles hidden windows when they are next shown.

Why per window: changing an *application* stylesheet re-polishes every widget in the process.
Measured on the development machine with the full window: 373–386 ms per switch (850
widgets), a UI stall. Per-window styling measured 28–33 ms for the theme call and 37–48 ms
including the following event processing; the first switch after start-up took 201 ms
(first-time polish). Settings, when visible, takes about 100 ms in its own turn.

A switch changes styles only:
* the camera, models, gesture control mode, gesture settings, the browser capture and a
  Doomscroll Together session continue;
* the console and session-panel states stay as they are;
* `test_runtime_theme_switch_touches_nothing_else` checks this.

## Persistence and migration

`AppearanceSettings.theme` (`black`, `white` or `gray`) is saved with the other settings.
* **Existing installations:** files from 0.9.0b1 and earlier have no theme and load as Black,
  the look those users already had.
* **New installations:** start in Black.
* **Invalid values:** an invalid value falls back to Black with a logged warning.

The Appearance page and the top bar show the same choice and stay synchronized.

## Typography and components

* **Font:** Segoe UI Variable Text (fallbacks: Segoe UI, Inter, Arial) at 10 pt; monospace
  (Cascadia Mono, then Consolas) only for diagnostics and the invitation code.
* **Hierarchy:**
  * product 11.5 pt semibold;
  * page titles 13 pt;
  * panel titles 11 pt;
  * section titles semibold in muted text;
  * session numbers 15–17 pt semibold;
  * hints 9 pt.
* **Casing:** sentence case everywhere in the interface; the uppercase report headings of
  Brief 008 were removed.
* **Components:**
  * primary button (accent fill);
  * secondary button (raised surface, border);
  * destructive button (red text on a red-tinted surface);
  * flat and link buttons;
  * segmented control (one rounded rectangle, the selected segment raised);
  * layer toggle;
  * inputs and spin boxes (no arrow buttons; keyboard and wheel work);
  * sliders, check boxes, menus, tabs, tables, scroll bars.
* **Focus:** a visible ring in the theme's focus colour. Segments keep keyboard focus only,
  so a mouse click does not leave a second highlight.
