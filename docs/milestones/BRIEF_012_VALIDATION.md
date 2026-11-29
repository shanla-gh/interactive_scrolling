# Brief 012: Director validation checklist

Version 0.12.0b1. All steps run on your computer. Nothing is uploaded.

## 0. Update (PowerShell, in `E:\interactive_scrolling`)

```powershell
git pull
.venv\Scripts\python.exe -m pip install -e . --no-deps
.venv\Scripts\python.exe -m interactive_scrolling
```

**Reload the browser extension** (0.5.1 → 0.6.0, playback protocol 4):
1. Open `edge://extensions` (or `chrome://extensions`).
2. On Interactive Scrolling, press "Reload".
3. Reload the YouTube Shorts tab.

## 1. Gaze Engine 2.0 (about 5 minutes)

1. Open Settings → Eye tracking → **Calibrate**.
   - It starts with a 2 s instruction, then 13 dots in a random order, then the head sweep.
   - Keep your head still; move only your eyes.
2. Read the result. It names any measured problem: head movement, lighting, camera placement.
3. Run **Accuracy check**, then **Show accuracy map**. Rings are where you looked, dots are the estimates, lines are the screen thirds.
4. Watch a few Shorts with *Point + heatmap*. Notes:
   - Expect the up-down position to be rough: about a quarter of the Short on your recordings.
   - Partly closed eyes now *hide* the point instead of moving it down.
5. Optional: lean in or back a lot. Diagnostics then shows "your viewing position changed since calibration".

**Please report:** the accuracy-check numbers (left-right, up-down, right third).

## 2. New gaze recordings (most useful for the next brief)

Close the app first (one camera). One command per recording, about 4 minutes each:

```powershell
.venv\Scripts\python.exe scripts\record_gaze.py --note "normal light, normal distance"
.venv\Scripts\python.exe scripts\record_gaze.py --note "head movement"
.venv\Scripts\python.exe scripts\record_gaze.py --note "lamp off / dim room"
.venv\Scripts\python.exe scripts\record_gaze.py --note "glasses on"    # if you wear glasses
```

- Files: `recordings\gaze\gaze_<date>_<time>_<id>.json`. They are never committed and contain no images or landmarks.
- Protocol 2 adds:
  - the 13-dot calibration;
  - a Short-shaped test area;
  - top-bottom transitions;
  - the new eye-corner and look-direction measurements;
  - a 1280-pixel comparison input.

**Evaluate** (prints Brief 011 against Engine 2.0 per recording):

```powershell
.venv\Scripts\python.exe scripts\evaluate_gaze_recording.py recordings\gaze\gaze_<id>.json
.venv\Scripts\python.exe scripts\gaze_research_012.py --dev recordings\gaze\<A>.json recordings\gaze\<B>.json --final recordings\gaze\<C>.json --out reports\b12\research_new
```

## 3. Open palm: Play / Pause

1. Reload the extension (step 0).
2. Switch to Live control and show an open palm: the Short pauses. Lower the hand.
3. Show the palm again: it resumes. Hold the palm up for several seconds: one toggle only.
4. Pause with the mouse, then show the palm: it resumes (the real state is read).
5. "Stop gesture control" and the emergency shortcut still stop everything. The palm never switches control off.

## 4. Doomscroll Studio (two computers, private VPN)

1. Install Tailscale or another VPN yourself on both computers (the app installs nothing). Host on the VPN address, join, let your friend in.
2. Press **Open Doomscroll Studio** in the Together panel. Check:
   - you are on the left, the Short in the middle, your friend on the right;
   - the activity bar;
   - the diagnostics strip.
3. Each of you ticks **Share my camera with my friend** and tries each view: camera picture, background removed, hand skeleton only.
4. Untick it: the picture must disappear at once on the other side.
5. Try: collapse panels; "Hide my friend's camera here"; Leave; Solo view.
6. On a plain home Wi-Fi without VPN, camera sharing must say it is not possible.

**Note:** the guest watches the Short through their own screen-sharing app. An integrated feed is blocked (see `docs/architecture/DOOMSCROLL_STUDIO.md`).

## 5. Theme toggle

Top bar: the round thumb slides Black ← Gray → White. Check click, drag, arrow keys, and that the name shows next to it.

## 6. Decisions needed

| Decision | Options |
|---|---|
| Long endurance runs B–F | Authorize (resumable runner `scripts\endurance_011.ps1`) or keep blocked |
| Shared Feed | Approve investigating the official embedded player (adds Qt WebEngine, about +150 MB) or keep external screen sharing |
| Webcam sharing on a plain LAN | Needs app-level encryption first (a new dependency or WebRTC) |
| Leftover temporary folders | 219 `is-*` folders (372 MB) in `%TEMP%` from earlier script runs; delete them? |
