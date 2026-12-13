# Director Data Collection Guide: Computer Vision Evolution

For: the Director. Prepared in Brief 015, for use at the start of Brief 016.

Nothing in this guide was requested during Brief 015. The tools it uses were built and
tested in Brief 015. Every command below was run in PowerShell on this computer
(30 November 2026). Two kinds of runs could not use the real camera:

* **Recordings of a person**, which Brief 015 does not allow. For these, the same commands
  were run with `--synthetic` added (a drawn test scene) and a scratch output folder. The
  camera path itself is the application's normal camera code, and was exercised by the
  camera benchmark.
* **iPhone imports.** A generated HEVC file stood in for an iPhone video, because no iPhone
  was connected.

**What this collection is for.** It lets Brief 016 study the gesture misses, especially
the phase lock: an upward swipe that is missed, so that its return is read as a downward
command. It also lets Brief 016 test circles and double fists on real hands, measure gaze
accuracy region by region, and decide whether a better camera matters. The analysis plan
is fixed in advance in `DATASET_PROTOCOL_016.md`, so the results cannot be bent afterwards.

## 1. At a glance

| Session | Recording time | Storage |
|---|---|---|
{{SUMMARY}}

In total about **{{TOTAL_MIN}} minutes of recording** and **{{TOTAL_GB}} GB** for the
laptop recordings. With setup and breaks, plan for:

* Session 0: 15 min;
* Session A: about 90 min;
* Session B: about 35 min;
* Session C: about 80 min.

Each session goes on a **different day** (0 and A can be the same day).

| Required | Optional |
|---|---|
| Session 0 (preflight) | the iPhone takes I016-01 to I016-03 |
| Session A: D016-01 to D016-06, D016-N1, D016-S1, D016-G1, D016-G2 | D016-04 and D016-06 if time is short (design material, not evaluation) |
| Session B: V016-01 to V016-03, V016-N1, V016-G1 | |
| Session C: H016-01 to H016-04, H016-N1, H016-N2, H016-S1, H016-G1, H016-G2 | |

That is 13 short prompted motion recordings, 5 gaze recordings, 4 ordinary-activity
recordings and 2 natural 10-minute scrolling sessions, plus 3 optional iPhone takes.
`DATASET_PROTOCOL_016.md` §3 explains why each amount is enough, and why more takes in one
sitting would add little.

**Nothing needs to be bought.** No studio light, no extra camera and no subscription is
needed. The laptop webcam is enough for a complete dataset. The iPhone is a comparison,
recorded on the phone itself; no iPhone driver or app is installed.

### What matters most (collect in this order of priority)

| Priority | Recordings | Recording time |
|---|---|---|
{{PRIORITY}}

*Essential* recordings let Brief 016 study the main failure (a missed upward stroke whose
return is read as a down command), natural scrolling and false commands, and evaluate on
untouched data. *High value* adds the new gestures, both hands, gaze and validation.
*Optional* adds the distance and amplitude study, lamp gaze and the iPhone comparison.
Collecting only the essential set is already useful; collect the rest when you can.

## 2. Rules that protect the data

1. **Behave naturally.** Do not slow down, exaggerate or hold still to help the app. Its
   failures are the point.
2. **Never retake because the app missed gestures.** Retake only for technical failures
   (each card lists them). Keep every failed take; never delete one. Record the retake as
   `<id>-r2`.
3. **Sessions A, B and C on three different days.** One day's recordings belong to one role.
   The tools enforce this and refuse to mix roles within a day.
4. **Session C (ids starting with H016) is the independent test. Do not watch it, open it
   in the annotation tool or analyse it.** The tools refuse to, on purpose. It is opened
   once, for one frozen Brief 016 candidate.
5. **Consent.** The recordings show your face. They stay on this computer, in
   `E:\interactive_scrolling\research_recordings`. They are never uploaded or committed.
   Every command needs `--consent` (gaze also `--gaze-consent`); the app asks for each
   recording. You can stop at any moment (Esc in the recording window, or Stop in the
   app), and you decide alone whether any recording is ever deleted.
6. Make sure no other person is visible in the recordings.

## 3. Setting up (each day)

**Camera position.** Sit as you normally scroll: laptop on the desk in front of you, screen
tilted so the camera sees your face and your chest. Your eyes should be about 50–70 cm from
the screen.

**Framing.** Your head is in the upper third of the picture. Your gesturing hand must stay
fully visible:

* at chest height;
* when raised in front of your shoulder.

The recording window shows the live picture; check it before the first prompt.

**Lighting.** No special equipment is needed. Three ordinary conditions are used:

* **L1:** ordinary room light, with the ceiling light on.
* **L2:** daylight from the window, with no lamp.
* **L3:** evening, with room light plus a desk lamp. Point the lamp at the wall, or at
  your face from the front and side, never into the camera.

Avoid a bright window directly behind you (your face goes dark). If you must, turn the
laptop so the window is to your side.

**Other apps.** Close Teams, Zoom, the Camera app and anything else that uses the camera.

**Every command** is run in PowerShell, in the project folder:

```powershell
cd E:\interactive_scrolling
```

## 4. Session 0: preflight (15 minutes, required, once)

1. **Free space.** At least 40 GB should be free on E:

   ```powershell
   Get-PSDrive E
   ```

   The "Free" column is in bytes; 40 GB is about 43 000 000 000. The tools refuse to
   start if a recording would leave less than 5 GB free. Do **not** record to drive C:,
   which is nearly full (about 20 GB free).

2. **Which cameras exist** (stores nothing):

   ```powershell
   .venv\Scripts\python.exe scripts\benchmark_camera_015.py --discover
   ```

   It lists index 0 for both backends (the laptop webcam).

3. **What the camera really delivers** today (5 s, stores nothing):

   ```powershell
   .venv\Scripts\python.exe scripts\benchmark_camera_015.py --index 0 --backend msmf --modes 1280x720@30 --seconds 5
   ```

   Expect "delivered [(1280, 720)] about 30 fps, unique about 30 fps, repeats 0".
   Fewer than 25 unique fps means too little light (the camera lengthens exposure); add
   light, then repeat.

4. **The protocol list:**

   ```powershell
   .venv\Scripts\python.exe scripts\research_record_015.py --list
   ```

5. **A 23-second test recording, D016-00** (card below). Afterwards, look at it:

   ```powershell
   .venv\Scripts\python.exe scripts\research_annotate_015.py research_recordings\D016-00
   ```

   Check that:

   * the green hand skeleton follows your hand;
   * the picture is sharp enough to see your fingers;
   * nothing is cut off.

   Close the window when done.

6. Repeat step 3 at the start of every session day (B and C), as a quick check that stores
   nothing.

{{CARDS_0}}

## 5. Session A: development (day 1, light L1, about 90 minutes with breaks)

Order, with breaks:

1. **Pilot first:** D016-01 only. Then check it before anything else:

   ```powershell
   .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-01
   .venv\Scripts\python.exe scripts\research_analyze_015.py research_recordings\D016-01 --unique-frames
   .venv\Scripts\python.exe scripts\research_annotate_015.py research_recordings\D016-01
   ```

   Continue only if all of these hold:

   * `verify` says `ok`;
   * the analysis reports `"unique_fps"` of at least 25 under `"unique_frames"` (fewer means
     the camera is repeating frames for lack of light: add light and record the pilot again);
   * in the annotation window your hand and the green skeleton are visible during the
     prompted strokes.

   If anything is off, stop and fix the camera, light or framing first (§11). Nothing else
   should be recorded until the pilot is right.
2. D016-02, D016-03, then **5 minutes' break**.
3. D016-07 (your other hand), D016-04, D016-05, D016-06, then **10 minutes' break** (walk
   around; hands rest).
4. D016-N1 (10 min of ordinary activity), then **5 minutes' break**.
5. D016-G1, D016-G2: first **calibrate the eyes in the app**, in Settings > Camera & Tracking
   > Eye tracking > Calibrate..., then close the app before starting the commands.
6. D016-S1: the natural session, in the app (instructions in its card and §8).

The prompted recordings (P-protocols) run in **Test Mode**: the app recognizes and records
but never acts on the browser. The natural session D016-S1 is **Live**, with real
consequences. The two are always reported separately.

During any prompted recording you can press:

* **M** for a missed gesture;
* **W** for a wrong reaction;
* **U** when unsure;
* **Esc** to stop early (the recording is kept and closed properly).

{{CARDS_A}}

## 6. Session B: validation (day 2, daylight L2, gaze under lamp L3, about 35 minutes)

Order:

1. V016-01, V016-02, V016-03.
2. 5 minutes' break.
3. V016-N1.
4. In the evening, with the desk lamp (L3): calibrate the eyes again in the app, close the
   app, then record V016-G1.

{{CARDS_B}}

## 7. Session C: independent evaluation (day 3, light L1, about 80 minutes with breaks)

**Do not watch, annotate or analyse any of these.** After each recording, only run its
`verify` command. A recording that does not verify must be reported, and needs a retake
(as `<id>-r2`). Order:

1. H016-01, H016-02, H016-03, H016-04, then 10 minutes' break.
2. H016-N1, H016-N2, then 5 minutes' break.
3. **Fresh eye calibration** in the app (Settings > Camera & Tracking > Eye tracking > Calibrate...). Close the
   app, then record H016-G1 and H016-G2.
4. H016-S1, the natural session in the app, set to "Independent evaluation (holdout)".

{{CARDS_C}}

## 8. The natural sessions in the app (D016-S1 and H016-S1)

1. Start the app:

   ```powershell
   .venv\Scripts\python.exe -m interactive_scrolling
   ```

   Then press **Start camera**, and open YouTube Shorts in the paired browser.
2. Open **Settings > Advanced > Research recording**:
   * **Folder:** choose `E:\interactive_scrolling\research_recordings` with **Choose...**
     (this needs doing once; the default folder is on C:).
   * **Stop after:** 10 minutes.
   * **Conditions:** for example `laptop camera, room light`.
   * **Use as:** "Development data" for D016-S1, "Independent evaluation (holdout)" for
     H016-S1.
   * **Recording id:** D016-S1 or H016-S1.
   * Tick **"I agree to record raw camera video of myself for this one recording"**.
   * Press **Start research recording**.
3. A red **● REC research** sign appears in the top bar, with the time left. It stays there
   while recording. Close Settings.
4. Set **Gesture control** to **Live** and scroll as you normally would.
5. When a gesture is missed, press **Ctrl+Alt+M**. When the app does something you did not
   intend, press **Ctrl+Alt+W**. When unsure, press **Ctrl+Alt+U**. These are system-wide
   shortcuts, using the same mechanism as the emergency Ctrl+Alt+D, and the app shows
   "MARKED" on the camera view. **Check them once at the start:** press Ctrl+Alt+U with the
   browser in front, and look for "MARKED" (this is the first real use; it was not tested
   with a browser in front during Brief 015). If the REC sign does not list the keys, or
   nothing is marked, carry on: the moments can still be found later from the recorded
   actions.
6. The recording stops by itself after 10 minutes. It also stops when you press **Stop
   research recording**, stop the camera or close the app. Settings then shows the frames,
   the dropped frames and the measured fps.

The emergency stop (Ctrl+Alt+D, Esc) works as always. It stops gesture control, not the
recording.

## 9. Optional iPhone comparison (during Session A)

There is nothing to install and nothing to connect while recording. The phone films
alongside the laptop:

1. In the iPhone Settings > Camera > Record Video, choose **1080p HD at 60 fps**. "Formats"
   may stay at High Efficiency (HEVC); the importer reads it.
2. Put the phone in a stand, or lean it securely just above or beside the laptop. Turn it
   to landscape, facing you. Do not hold it.
3. For I016-01 (with D016-01) and I016-02 (with D016-05):
   * start the phone recording first, then the laptop command;
   * when "Get ready" appears, **clap once** in front of both cameras;
   * stop the phone after the laptop says Done.

   For I016-03 (with D016-G1), skip the clap: the white flash at the start and end of the
   gaze protocol aligns the two videos.
4. Use the **rear** camera if you can. With the front camera and the iPhone setting
   *Settings > Camera > Mirror Front Camera* on, add `--mirrored` to the import command
   (otherwise left and right would be swapped in the data).
5. Copy the videos to the PC with the cable: File Explorer > Apple iPhone > Internal
   Storage > DCIM, to any folder such as `C:\Users\<you>\Videos\iphone016`. Then run each
   card's import command with the copied file's path. The original file is never changed
   or deleted.

{{CARDS_I}}

## 10. After each session

```powershell
.venv\Scripts\python.exe scripts\research_dataset_015.py list
.venv\Scripts\python.exe scripts\research_dataset_015.py verify
```

Every line should end in `ok`.

* "changed since registration" means a file was altered after recording. Report it; do not
  try to fix it.
* A missing recording in `list` means the registration failed (for example, two roles on
  one day). Register it by hand, with the role of that session:

  ```powershell
  .venv\Scripts\python.exe scripts\research_dataset_015.py register D016-01 --role development --group 20261201
  ```

  Use the recording day as the group.

**Development** recordings (D016, V016 later) can be looked at freely, for example:

```powershell
.venv\Scripts\python.exe scripts\research_analyze_015.py research_recordings\D016-01
```

This prints a summary and the suspicious moments. **Holdout recordings (H016) are refused**
by both the analysis and the annotation tool.

Making a backup to an external drive is fine and your decision. Never upload the recordings
or put them in the repository.

## 11. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| "This records raw camera video of you. Add --consent" | the command needs `--consent` (gaze also `--gaze-consent`) |
| "not enough free space" | free space on E: (`Get-PSDrive E`); recordings need 0.3 GB per minute plus 5 GB spare |
| "... already exists (recordings are never overwritten)" | that id was used; use `<id>-r2` |
| The window stays at "Starting camera..." | another app holds the camera: close it. Or try `--backend dshow` (tested: same 30 fps) |
| Measured fps below 25 | too dark (the camera lengthens exposure): add light (L1 / L3) |
| "dropped" frames above 1 % | the computer is busy: close other programs, retake (technical failure) |
| The skeleton jumps or disappears | low light, motion blur or a hand at the picture's edge. If your hand was in view and the light was normal, keep the take: it is useful data |
| "dataset registration failed: session group ... already has role(s)" | two roles were recorded on the same day. The recording itself is fine. Register it by hand (§10) with its role and a group of its own, e.g. `--group 20261202B`, and record the rest of that session on its own day |
| The REC sign does not show the Ctrl+Alt keys | another program owns those shortcuts; continue without markers |
| A white screen flashes during gaze recordings | intended: it is the sync flash (0.5 s at start and end) |
| "refused: ... independent holdout" | intended: H016 recordings are not opened before the frozen evaluation |

## 12. Laptop-only fallback

The iPhone takes are optional. Sessions 0, A, B and C are complete without them. If the
laptop camera fails entirely, a USB webcam can be used: `--discover` shows its index, and
`--camera <index>` selects it (with the benchmark run first). The camera used goes in
`--conditions`. Do not mix cameras within one session.

## 13. Brief 016A compatibility check (13 December 2026)

Nothing in sessions 0, A, B or C changes for you. Brief 016A checked that what you record can
be analysed by the new tools, and found and fixed one gap.

* **The gap (fixed):** the research lab of Brief 016A read only the older landmark files, and
  none of this guide's 16 prompt labels (`intended_up`, `circle_cw`, `ambiguous`, …) were known
  to its scoring table. `research/sessions.py` now reads these recordings directly and maps
  every label to what it may be scored for; `ambiguous` is never scored; an unknown label stops
  the analysis instead of being guessed. A test fails if a protocol gains a label without a
  mapping.
* **Pilot (synthetic, as in Brief 015):** P00 recorded with `--synthetic` to a scratch folder:
  640 frames, 0 dropped, `verify` OK, both prompts mapped (`ordinary_activity` → negative,
  `intended_up` → direction), the lab ran on it. The drawn test scene contains no hand and is a
  still image, so every frame is an exact repeat: that is the scene, not a camera fault.
* **The frame-rate check was too weak (fixed):** every card accepted a recording on the
  *delivered* rate (F ≥ 25). A camera that repeats every other frame delivers 30 fps but only
  15 new images, and would have passed. Every frame is now checked for being an exact repeat,
  the script prints `unique U fps` (the app shows it too), and every card now accepts on
  **U ≥ 25**. The preflight check in step 3 of section 4 is unchanged. Diagnostics → Tracking
  shows the same measurement live.
* **One priority changed: D016-05 is now Essential** (+3 min; 63 min in all). Brief 016A built
  two candidates — Double Fist (0 false events in 19.6 min of old recordings) and circular
  Refresh — whose next step needs real circles and double fists, and D016-05 is the only
  recording that has them. Without it, Brief 016B could not evaluate either. With 4 double fists
  per hand it gives a first look, not a validated rate. No recording was added or removed.
* **Holdout protection** now also covers these folders: the lab refuses any session registered
  as holdout (H016-…).
* **Disk:** drive C: has about **5.7 GB** free today (the guide said about 20 GB). Record to E:
  only, as written; the tools refuse to start below 5 GB free on the target drive.
* **Hand colour:** the app's hand overlay now changes colour when an action is confirmed. The
  prompted recordings run in Test Mode, where the colour does not change (the bones turn dashed
  instead), so it does not affect the protocols.
