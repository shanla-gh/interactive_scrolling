# Brief 011 validation (Director)

What only a person, a second computer or an authorization can settle. Everything else was
checked automatically (`docs/milestones/BRIEF_011_REPORT.md`). Tick each line; note numbers.

## 0. Update (PowerShell, in the repository)

```powershell
git pull
.venv\Scripts\python.exe -m pip install -e . --no-deps
.venv\Scripts\python.exe -m interactive_scrolling
```

Browser extension: unchanged since 0.10.0b1 (0.5.1); no reload needed. (Reload it at
`edge://extensions` only if the app says it is outdated.)

## 1. Gaze calibration and accuracy (about 10 minutes) - the main open item

1. Start the camera. Settings -> Eye tracking -> **Calibrate...**: look at the 9 dots, then
   keep looking at the centre dot while slowly moving your head. Note the result text.
2. **Run accuracy check** (from the result box). Note: fixation median px, region accuracy,
   inside-the-Short error and region accuracy, tracking availability.
3. Settings -> Eye tracking -> On the Short -> *Gaze point and heatmap*. Watch a few Shorts:
   * Does the point roughly follow where you look (top / middle / bottom, left / right)?
   * Look clearly next to the Short: "Gaze: outside the video".
   * Close your eyes for 2 s: the point disappears.
   * Swipe to the next Short: the heatmap starts again.
4. Move your head 5-10 cm sideways and lean back: does the point stay roughly right?
5. Try *Gaze trail* and *Heatmap*; change opacity; *Reset heatmap*; switch *Heatmap covers*
   to *Recent viewing*.
6. Note anything that looks wrong, jumpy or slow.

Pass criteria for "usable as a coarse indicator": the point is in the right third of the
Short most of the time while you look steadily; no point while your eyes are closed or you
look away. A precise point is **not** expected from a webcam.

## 2. Gaze recordings for the next gaze brief (3 minutes each)

Close the app. Then, ideally 2-3 times (for example with and without glasses, day and
evening light):

```powershell
.venv\Scripts\python.exe scripts\record_gaze.py --note "describe glasses and light"
.venv\Scripts\python.exe scripts\evaluate_gaze_recording.py recordings\gaze\gaze_<id>.json
```

Keep the recordings local; report the evaluation output (or keep it for the next run).

## 3. Doomscroll Together gaze (two computers, about 20 minutes)

Needs a second computer, both on Tailscale (or another WireGuard VPN). Both calibrated. Follow
`docs/guides/DOOMSCROLL_TOGETHER.md` -> *Two-computer check* and then *Two-computer gaze
check*. Note the delay of the friend's marker and whether ordinary Wi-Fi correctly refuses
gaze sharing.

## 4. Long real-camera runs (needs your authorization)

The remaining Brief 010 long sessions B-F (about 3.5 hours) were **not run**: Brief 011
allowed them only with your explicit authorization. To authorize and run them (they skip
completed runs, check memory before each run and stop safely when memory is low):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\endurance_011.ps1 -Status
powershell -ExecutionPolicy Bypass -File scripts\endurance_011.ps1
```

Stop after the current run: create `reports\b11_endurance.stop`. Close other heavy
applications first; keep the camera free.

## 5. Chrome (about 10 minutes)

Chrome no longer loads extensions from the command line, so it was not tested automatically.
In Chrome: `chrome://extensions` -> Developer mode -> Load unpacked -> the repository's
`browser_extension` folder. Pair it (Settings -> Browser), open YouTube Shorts and check:
live preview; next / previous / pause / like with gestures; close Chrome and reopen it (the
app reconnects); *Reload* the extension (it reconnects).

## 6. Installer (optional, a few minutes)

Unzip `dist\InteractiveScrolling-0.11.0b1-windows-x64.zip` somewhere, double-click
`Install.cmd`. Check the Start Menu entry starts the app, Windows Settings -> Apps lists
"Interactive Scrolling (beta)", and uninstalling from there removes it but keeps your settings.
This installs next to (not over) your current way of running the app. Better: on a second,
clean Windows computer.

## 7. Decisions

* Gaze: is a coarse indicator useful as is, or does it need another optimization brief?
* Signing: Azure Artifact Signing or an OV certificate (`docs/WINDOWS_DISTRIBUTION.md`)?
* Authorize the long runs (section 4)?
