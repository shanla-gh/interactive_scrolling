# Brief 013: Director validation checklist

Version 0.13.0b1. All steps run on your computer. Nothing is uploaded.

## 0. Update (PowerShell, in `E:\interactive_scrolling`)

```powershell
git pull
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -e . --no-deps
.venv\Scripts\python.exe -m interactive_scrolling
```

`requirements.txt` adds **cryptography 50.0.2** (encrypted webcam sharing). The first
command installs it.

**Reload the browser extension** (0.6.0 → 0.6.1: window position for Normal Mode gaze, and the
playback position for the Shared Feed):
1. Open `edge://extensions` (or `chrome://extensions`).
2. On Interactive Scrolling, press "Reload".
3. Reload the YouTube Shorts tab.

At the first start a notice "SWIPE CALIBRATION ADJUSTED" may appear. Your saved swipe
calibration has been brought inside the new bounds: speed at least 1.8 hand lengths per second,
and up and down no more than 1.2 × apart. To start over, open Settings → Gestures →
*Practice and calibrate…* and press **Restore standard recognition**.

## 1. Motion: the reported failure (about 5 minutes)

1. Normal Mode, Shorts open, pointing-finger control.
2. Make **small** upward movements that should not count, and let your hand come back down
   naturally. **Expected:** no Previous Short. The gesture panel may say "Ignored: this looked
   like your hand moving back after a movement that was too short to count."
3. Swipe up normally five times, letting the hand return. Expected: five Next, no Previous.
4. A quick flick up, then deliberately down past where you started. Expected: Next, then
   Previous.
5. Quick flicks (fast, short). **Known limitation:** a flick that starts while the hand is
   just reappearing, or that blurs the pointing pose, can still be missed.

**Please report:** how many wrong Previous Shorts you saw, and whether flicks feel missed.

## 2. New motion recordings (the most useful input for the next brief)

Close the app first (one camera). About 6 minutes each:

```powershell
.venv\Scripts\python.exe scripts\record_gestures.py --session 13 --hand right
.venv\Scripts\python.exe scripts\record_gestures.py --session 13 --hand left
.venv\Scripts\python.exe scripts\record_gestures.py --session 13 --hand right --holdout H013-01
```

* The prompts include normal up and down with returns, fast flicks, slow ups, whole-hand
  swipes, small ups that must **not** count, an up followed by a deliberate down, rhythm
  sequences, stop and half-heart, and 45 s of ordinary activity.
* Files: `recordings\gestures_s13*.json` and `recordings\holdout\holdout_H013-01_s13right.json`.
  They are never committed. The held-out one must not be inspected while tuning.
* Score them (development and held-out reported separately):

```powershell
.venv\Scripts\python.exe scripts\benchmark_motion.py (Get-ChildItem recordings\gestures_s13*.json).FullName (Get-ChildItem recordings\holdout\holdout_H013*.json).FullName --holdout "*H013*"
```

## 3. Gaze in Normal Mode (half-screen browser)

1. The browser with Shorts on one half of the screen, the app on the other half.
2. Settings → Eye tracking → *Point + heatmap*, then click into the browser so the app is not
   the active window.
3. **Expected:** the status says "Gaze: on the Short in the browser", and the heatmap builds up
   for that Short. Nothing is drawn over the browser.
4. Diagnostics → "Gaze mapping" shows the target and the inside / outside counts.

A second protocol-2 gaze recording (held out) helps the next gaze run:

```powershell
.venv\Scripts\python.exe scripts\record_gaze.py --note "normal light, held out"
```

## 4. Build without gaze (optional)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -PublicBuild
```

The resulting `dist\InteractiveScrolling` has no screen-gaze sections, and no gaze runs.
Eye analytics stay.

## 5. Doomscroll Studio webcam sharing (two computers, when you want to)

* Webcam sharing is now **encrypted (TLS 1.3)**, and therefore also allowed on a plain home
  network, not only Tailscale. Both computers need 0.13.0b1.
* Target 24 frames per second. On one computer it measured 24 each way.
* **Please report:** the frame rate you see, and whether it stutters.

## 6. Shared Feed prototype (development runs only)

1. Host: start a Doomscroll Together session and let the friend in. Tick **"Let my friend play
   the same Short from YouTube"**.
2. Guest: press **"Watch the same Short here"**. A window plays the Host's Short from YouTube in
   the official player (it starts muted; use YouTube's own volume control). It follows the
   Host's pause and next.
3. This needs Qt WebEngine, which a development install has. The packaged build does not
   include it yet (a size decision for you, about +350 MB uncompressed).

## 7. Decisions requested

1. Authorise the next dedicated Motion Engine run once the Brief 013 recordings exist.
2. Include Qt WebEngine (Shared Feed) in the package, or keep it out.
3. A public distribution repository: whether it carries source, and its licence
   (`docs/DISTRIBUTION_STRATEGY.md`).
4. The B–F endurance runs remain unauthorised (prepared: resumable runner
   `scripts\endurance_011.ps1`).
5. The 219 `is-*` temporary folders (372 MB) are still there. They are deleted only on your
   instruction.
