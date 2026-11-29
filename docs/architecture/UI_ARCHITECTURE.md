# UI architecture: the cinema workspace (Brief 010)

The Studio window puts the YouTube Short in the centre and keeps the camera as a supporting
interaction surface. Everything that is not time-critical lives in Unified Settings
([SETTINGS.md](SETTINGS.md)); themes are described in [THEMES.md](THEMES.md).

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ Interactive Scrolling  beta  ● Camera on   [Black|White|Gray] [Studio|Broadcast] Settings [Stop camera] │
├───────────────┬──────────────────────────────────────┬───────────────────────┤
│ Your camera   │                                      │ Your session        » │
│ [ webcam ]    │            ┌─────────┐               │ ● You  · ● Friend     │
│ Session time  │            │  Short  │  (9:16,       │ Doomscroll Together   │
│ Gesture ctrl  │            │         │   centred)    │ Host | Join | End     │
│ Off|Test|Live │            └─────────┘               │ Today · Browser       │
│ feedback      │  ● Live from your browser · 30 fps   Focus view               │
│ Open / Show   │                                      │                       │
│ [Stop gesture control]                               │                       │
├───────────────┴──────────────────────────────────────┴───────────────────────┤
│ ▸ Diagnostics   CAM 30 FPS  LATENCY 2 ms  CPU 3 %  RAM 210 MB  ...   Copy diagnostics │
└──────────────────────────────────────────────────────────────────────────────┘
```

## Structure (`ui/main_window.py`)

| Region | Widget | Notes |
|---|---|---|
| Top bar | `QFrame#topBar` | brand, version (hidden below 1100 px), camera state, theme `SegmentedControl`, presentation `SegmentedControl` (Studio / Broadcast), Settings, Start / Stop camera |
| Workspace | `QSplitter` with three panes | the user drags the 1 px handles; widths are saved (debounced 400 ms) |
| Left | `QScrollArea` → `#leftPanel` | camera view, hand state, session time, `ControlBar`; scrolls vertically on short windows, never horizontally |
| Centre | `#cinema` | `PreviewView` (9:16, centred, as large as fits) and one status line with Focus view |
| Right | `SessionPanel` | expanded panel or a 40 px strip (`CollapsedStrip`) |
| Bottom | `DiagnosticsConsole` | one summary line or the tabbed technical console |

Layout rules:

* **Camera:** the view keeps the picture's shape at the panel width (no cropping: hands at the
  image edges stay visible). Its height follows the frame's aspect, or the requested
  resolution before the first frame.
* **Short:** keeps 9:16, centred both ways. Released space (a collapsed session panel, a
  hidden console, Focus view) goes to the centre pane, and the picture grows only while the
  height allows. It is never stretched sideways.
* **Default side-panel widths shrink with narrow windows** (27 % / 26 % of the workspace, at
  most 340 / 300 px), so on a 1366 × 768 laptop at 150 % the Short keeps the largest share.
  Widths the user dragged are kept as they are.
* **Minimum window:** 860 × 480 logical pixels, which fits a 1366 × 768 screen at 150 %.

## Panels

* **Gesture control (`ui/control_bar.py`):** Off / Test / Live as one segmented control.
  Live shows in red with a text label ("Gestures control YouTube"), never colour alone.
  * **Feedback block:** shows the recognized gesture and the requested action at once. The
    outcome reads "Waiting for the browser..." until the dispatcher reports a final status
    (verified by the extension), then Successful, Not done, Failed or Not confirmed.
  * **Quick controls:** Open (Practice, Gestures, Camera) opens Unified Settings pages.
    Show (Skeleton, Vectors, Eyes) toggles the same settings as the Settings pages.
  * **Stop gesture control:** always visible, including in Focus view.
* **Your session (`ui/session_panel.py`):**
  * Participants: you, and your friend in Doomscroll Together.
  * Doomscroll Together actions: Host, Join, Let them in, Remove, Leave, End.
  * The latest shared action and who made it, Today's numbers, and a compact browser and
    preview state.
  * Collapsing hides widgets only: the session, its permissions and the browser capture are
    untouched. The strip shows a status dot and the participant count while a session
    runs, and a browser dot.
* **Focus view:** a layout preference, not a mode. It hides Your session, the console,
  session time and the secondary gesture rows. The camera, the Short, Off / Test / Live,
  feedback and Stop stay. "Exit focus view" sits where "Focus view" was.

## Transitions

Panels open and close immediately. An animated splitter would resize the camera and the Short
on every animation frame (both repaint and the Short is rescaled), and the brief prefers a
stable immediate transition to an animation that could stall the interface. Gesture feedback
fades with the bounded 40 ms timer from Brief 009 (no repaint loop).

## Product states

| State | Where it shows |
|---|---|
| Camera off / starting / error | top-bar camera state (text and colour), message in the camera view |
| No hand in view | "No hand in view" above the camera |
| Gesture control Off / Test / Live | segmented control and state text |
| Browser not connected | status line under the Short, Browser section, message in the Short area with the next step |
| Live preview off, paused (tab left Shorts) | status line and message in the Short area |
| Doomscroll Together inactive, waiting for approval, connected, reconnecting, ended | participants rows, Together headline, collapsed-strip dot |
| Optional tracking unavailable | Settings pages disable the option and say why (face landmarks, segmentation) |

## Diagnostics console (`ui/console.py`)

* **Collapsed:** one summary line of technical figures, in order of importance. Narrow
  windows drop the last figures instead of clipping them.
* **Expanded tabs:**
  * Activity: gesture history and log.
  * Recognition.
  * Camera: requested and delivered resolution and fps, processing, frames captured, processed
    and skipped, latency, displayed fps.
  * Performance.
  * Eye tracking: face-landmark worker state and timing, active features, calibration, head
    pose, gaze estimate with quality.
  * Browser and Together.
* **No hidden rendering:** the detail panels and the Camera and Eye tracking texts refresh
  only while the console is expanded and on screen; collapsing it does not stop any
  measurement.
* **Height:** at most about a third of a short window.
* **Copy diagnostics:** redacts codes, tokens, page addresses and images (unchanged).
