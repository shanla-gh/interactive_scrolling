# Brief 010 validation (Director)

About 30 minutes for the interface, plus optional parts: the gaze check (5 minutes),
held-out recordings (about 30 minutes) and two computers (10 minutes).

## 0. Update

```powershell
cd E:\interactive_scrolling
git pull
.venv\Scripts\python.exe -m pip install --no-deps -e .
scripts\run.ps1
```

**Reload the browser extension** (it changed to 0.5.1): open `edge://extensions` and press
**Reload** on Interactive Scrolling. The pairing code and port are kept.

## 1. Cinema workspace (10 min)

1. Start the camera. In YouTube, open a Short, click the extension icon and choose **Show
   this Short in the app**. Check:
   * the Short is the centre of the window, undistorted (9:16);
   * the line under it reads "Live from your browser · N fps".
2. Drag the two thin lines between the panels.
   * The camera keeps its whole picture (no cropping).
   * The Short grows or shrinks without stretching.
   * Restart the app: the widths are remembered.
3. Press **»** on Your session.
   * It becomes a narrow strip and the Short gets the space.
   * **«** brings it back; restart: the state is remembered.
4. **Focus view** (under the Short).
   * Only the camera, the Short and gesture control remain; Stop gesture control stays
     visible.
   * **Exit focus view** restores everything.
5. Make the window small (and try it maximized). Check that nothing is clipped or overlaps,
   and that there is no horizontal scrolling.

## 2. Themes (5 min)

1. Click **Black | White | Gray** in the top bar: each switches at once.
   * Gesture control state, the preview and the camera keep running.
   * The camera image and the Short never change colour.
2. In each theme open **Settings** and look through a few pages; open the **Diagnostics**
   console. Do all three look intentionally designed?
3. Restart: the last theme is kept.

## 3. Settings (5 min)

* **Settings** opens one window with 11 pages. Each page should be understandable without
  engineering knowledge.
* **Open: Gestures / Camera** under the camera, **Setup and pairing** in Your session and the
  overlay's Settings button open the right page.
* **Show: Skeleton / Vectors / Eyes** under the camera match the same options in Settings.

## 4. Gesture control and feedback (5 min)

1. **Live**, swipe up. Under the camera:
   * Gesture "Swipe up" and Action "Next Short" appear at once;
   * Outcome reads "Waiting for the browser..." and then "Successful" only after the
     Short changed.
2. Swipe down, try the half-heart and the open palm. With the browser in front, swipe left and
   right (tabs).
3. **Stop gesture control** (or Ctrl+Alt+D) returns to Off at once.
4. Does gesture control still feel like the Brief 009 version you approved?

## 5. Broadcast and Background (5 min)

* **Broadcast**: the overlay appears; Settings on the overlay opens Settings -> Broadcast.
* **Transparent background**, the clown and the Eyes layer work.
* Switch themes while in Broadcast: the transparent background stays transparent.
* Settings -> General -> **Run in the background now**; restore from the tray icon.
* Optional: OBS **Display Capture** of the screen with the overlay (works);
  **Window Capture** with the Windows 10 method has not been verified.

## 6. Optional: gaze accuracy (5 min)

Settings -> Eye tracking -> **Measure gaze accuracy...** with the camera running:
* look at the 18 dots (about 40 s) with your head still;
* the result is one sentence (median error, region accuracy, tracking availability);
* repeat once after moving your head about 15 cm to the side (head-movement sensitivity);
* each run saves only its numbers under `gaze_accuracy\` in the data folder (Settings ->
  Privacy & system -> Open the data folder).

Please send both results. They are the first real gaze accuracy numbers and decide whether a
passive gaze indicator is worth considering after the beta.

## 7. Optional: held-out recordings (about 30 min)

These recordings are **only** for evaluation; they will never be used for tuning. Each has an
identifier; files go to `recordings\holdout\` and are never overwritten.

| ID | Command | Contents | Time |
|---|---|---|---|
| H010-01 | `.venv\Scripts\python.exe scripts\record_gestures.py --session 5 --hand right --holdout H010-01` | finger and fist swipes in all directions, right hand | 3 min |
| H010-02 | `... --session 5 --hand left --holdout H010-02` | the same, left hand | 3 min |
| H010-03 | `... --session repeats --holdout H010-03` | rapid repeated and alternating swipes | 3 min |
| H010-04 | `... --session 4 --hand right --holdout H010-04` | four-direction swipes, half-heart and open palm (calibration part, then evaluation part) | 5 min |
| H010-05 | `... --session negatives --minutes 10 --holdout H010-05` | ordinary computer use without gestures: typing, mouse, drinking, touching your face, moving the hands for other reasons | 10 min |

Recordings contain hand landmarks only (no images).

## 8. Optional: two computers (10 min)

The procedure is in [DOOMSCROLL_TOGETHER.md](../guides/DOOMSCROLL_TOGETHER.md#two-computer-check-about-10-minutes-not-yet-done).

## Reply

For each section: OK, or what looked wrong (a screenshot helps). Please say especially whether
all three themes feel equally finished, whether the Short is big enough at your usual window
size, and whether the session panel collapses the way you expect.
