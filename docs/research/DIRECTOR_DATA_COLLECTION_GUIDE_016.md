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
| 0 | 23 s | 0.1 GB |
| A | 36 min | 10.9 GB |
| B | 13 min | 3.8 GB |
| C | 41 min | 12.2 GB |
| A, optional iPhone | 6 min (filmed during D016-01, D016-05, D016-G1) | about 9.3 GB |

In total about **90 minutes of recording** and **27 GB** for the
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
| Essential | D016-00, D016-01, D016-02, D016-03, D016-05, D016-N1, D016-S1, H016-01, H016-02, H016-03, H016-N1, H016-N2, H016-S1 | 63 min |
| High value | D016-06, D016-07, D016-G1, D016-G2, H016-04, H016-G1, H016-G2, V016-01, V016-02, V016-03, V016-N1 | 23 min |
| Optional | D016-04, V016-G1, I016-01, I016-02, I016-03 | 10 min |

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

#### D016-00  (Essential; session 0, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-00 |
| 2. Research objective | Preflight: camera, light, framing and the measured frame rate on the day. Not used as training data. Protocol P00: Camera, light and framing check; measures the real frame rate. Not training data. |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 23 s (20 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (10 s) Sit as you normally scroll. Show one hand, then rest.<br>2. (10 s) Point and swipe UP three times, at your normal speed. |
| 16. Repetitions | see the prompts |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Prompts become draft labels; you confirm or correct them later in the annotation tool (Brief 016). During recording press M (missed), W (wrong), U (unsure) whenever you notice one |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P00 --id D016-00 --conditions "laptop camera, room light" --consent` |
| 21. Expected output | D016-00\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-00  →  'D016-00: ok' |
| 24. Estimated storage | about 118 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |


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

#### D016-01  (Essential; session A, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-01 |
| 2. Research objective | The phase-lock material: upward strokes with their natural returns at four speeds. Protocol P01: Fast and slow upward finger strokes with the natural way back: the phase-lock material (a missed up whose return is read as down). |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 99 s (96 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (20 s) Swipe UP, then let the finger come back however it naturally does. 6 times, normal speed.<br>3. (4 s) Rest your hands normally (no gestures).<br>4. (20 s) Quick FLICKS up with the finger (wrist still). 6 times.<br>5. (4 s) Rest your hands normally (no gestures).<br>6. (20 s) SLOW, clear swipes up. 4 times.<br>7. (4 s) Rest your hands normally (no gestures).<br>8. (20 s) Scroll UP rhythmically as when skipping Shorts, 8 times in a row. |
| 16. Repetitions | intended_up x6, intended_up x6, intended_up x4, intended_up x8 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Prompts become draft labels; you confirm or correct them later in the annotation tool (Brief 016). During recording press M (missed), W (wrong), U (unsure) whenever you notice one |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P01 --id D016-01 --conditions "laptop camera, room light" --consent` |
| 21. Expected output | D016-01\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-01  →  'D016-01: ok' |
| 24. Estimated storage | about 507 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### D016-02  (Essential; session A, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-02 |
| 2. Research objective | Down, left and right strokes, single and rhythmic, with natural returns. Protocol P02: Down, left and right with natural returns, both speeds. |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 89 s (86 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (20 s) Swipe DOWN, let the finger return naturally. 6 times.<br>3. (4 s) Rest your hands normally (no gestures).<br>4. (20 s) Scroll DOWN rhythmically, 6 times in a row.<br>5. (4 s) Rest your hands normally (no gestures).<br>6. (15 s) Swipe to YOUR LEFT, 5 times.<br>7. (4 s) Rest your hands normally (no gestures).<br>8. (15 s) Swipe to YOUR RIGHT, 5 times. |
| 16. Repetitions | intended_down x6, intended_down x6, intended_left x5, intended_right x5 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Prompts become draft labels; you confirm or correct them later in the annotation tool (Brief 016). During recording press M (missed), W (wrong), U (unsure) whenever you notice one |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P02 --id D016-02 --conditions "laptop camera, room light" --consent` |
| 21. Expected output | D016-02\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-02  →  'D016-02: ok' |
| 24. Estimated storage | about 456 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### D016-03  (Essential; session A, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-03 |
| 2. Research objective | Natural return versus deliberate opposite, missed-stroke recovery, entering, occlusion, leaving. Protocol P03: Distinguish a natural return from a deliberate opposite command; a deliberately missed first stroke and what happens next; the hand entering and leaving the picture. |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 108 s (105 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (20 s) UP, pause one second, then a clear DOWN. Repeat 4 times.<br>3. (4 s) Rest your hands normally (no gestures).<br>4. (20 s) Make a SMALL, half-hearted up that should not count, then a real UP. 4 times.<br>5. (4 s) Rest your hands normally (no gestures).<br>6. (15 s) Bring your hand INTO the picture already moving up, 4 times.<br>7. (4 s) Rest your hands normally (no gestures).<br>8. (15 s) Swipe UP while your OTHER hand briefly passes in front of it, 3 times.<br>9. (4 s) Rest your hands normally (no gestures).<br>10. (15 s) Move your hand in and out of the picture without gestures. |
| 16. Repetitions | intended_up x4, ambiguous x4, intended_up x4, intended_up x3 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Prompts become draft labels; you confirm or correct them later in the annotation tool (Brief 016). During recording press M (missed), W (wrong), U (unsure) whenever you notice one |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P03 --id D016-03 --conditions "laptop camera, room light" --consent` |
| 21. Expected output | D016-03\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-03  →  'D016-03: ok' |
| 24. Estimated storage | about 553 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### D016-04  (Optional; session A, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-04 |
| 2. Research objective | Whole-hand motion, distance, amplitude, relaxed versus deliberate. Protocol P04: Whole-hand directional motion (open, relaxed, fist) and the same finger stroke at two distances and two sizes. |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand); step 4-5 move as prompted |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 139 s (136 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (15 s) Whole hand, open palm: move UP 4 times.<br>3. (15 s) Whole hand, any shape: move DOWN 4 times.<br>4. (4 s) Rest your hands normally (no gestures).<br>5. (15 s) Lean back (about 30 cm further): finger swipes UP, 4 times.<br>6. (15 s) Lean in (about 20 cm closer): finger swipes UP, 4 times.<br>7. (4 s) Rest your hands normally (no gestures).<br>8. (15 s) Very SMALL but intended swipes UP, 5 times.<br>9. (15 s) LARGE swipes UP, 4 times.<br>10. (4 s) Rest your hands normally (no gestures).<br>11. (15 s) RELAXED, lazy swipes UP, as when tired. 5 times.<br>12. (15 s) RELAXED, lazy swipes DOWN. 5 times. |
| 16. Repetitions | intended_up x4, intended_down x4, intended_up x4, intended_up x4, intended_up x5, intended_up x4, intended_up x5, intended_down x5 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Prompts become draft labels; you confirm or correct them later in the annotation tool (Brief 016). During recording press M (missed), W (wrong), U (unsure) whenever you notice one |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P04 --id D016-04 --conditions "laptop camera, room light" --consent` |
| 21. Expected output | D016-04\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-04  →  'D016-04: ok' |
| 24. Estimated storage | about 712 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### D016-05  (Essential since Brief 016A; session A, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-05 |
| 2. Research objective | Existing static gestures and the Brief 016 candidates (circles, double fists) with their look-alikes. Protocol P05: Open palm and half-heart (existing), circles and double fists (Brief 016 research), and the ordinary hand movements they must not be confused with. |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 185 s (182 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (15 s) Show an OPEN PALM, hold one second, lower. 4 times.<br>3. (15 s) Show the HALF-HEART, hold, lower. 4 times.<br>4. (4 s) Rest your hands normally (no gestures).<br>5. (20 s) Draw CLOCKWISE circles with the FINGER, 4 times (natural circles).<br>6. (20 s) Draw COUNTER-CLOCKWISE circles with the FINGER, 4 times.<br>7. (20 s) Whole hand: CLOCKWISE circles, 3 times.<br>8. (20 s) Whole hand: COUNTER-CLOCKWISE circles, 3 times.<br>9. (4 s) Rest your hands normally (no gestures).<br>10. (20 s) RIGHT hand: open, close, open, close (a double fist). 4 times.<br>11. (20 s) LEFT hand: double fist, 4 times.<br>12. (20 s) Open and close your hands casually, as people do without meaning anything. |
| 16. Repetitions | open_palm x4, half_heart x4, circle_cw x4, circle_ccw x4, circle_cw x3, circle_ccw x3, double_fist_right x4, double_fist_left x4 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Prompts become draft labels; you confirm or correct them later in the annotation tool (Brief 016). During recording press M (missed), W (wrong), U (unsure) whenever you notice one |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P05 --id D016-05 --conditions "laptop camera, room light" --consent` |
| 21. Expected output | D016-05\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-05  →  'D016-05: ok' |
| 24. Estimated storage | about 947 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### D016-06  (High value; session A, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-06 |
| 2. Research objective | Arbitration conflicts between gestures. Protocol P06: Moments where two gestures could both be read: the material for deciding which wins. |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 110 s (107 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (15 s) Open your palm WHILE moving the hand upward, 3 times.<br>3. (15 s) Swipe UP and end with an open hand, 3 times.<br>4. (4 s) Rest your hands normally (no gestures).<br>5. (20 s) Start a CLOCKWISE finger circle with an upward stroke, 3 times.<br>6. (15 s) Swipe UP with a slight curve (not a circle), 4 times.<br>7. (4 s) Rest your hands normally (no gestures).<br>8. (15 s) RIGHT-hand double fist while the hand drifts sideways, 3 times.<br>9. (15 s) Form the HALF-HEART while moving the hand slightly, 3 times. |
| 16. Repetitions | open_palm x3, intended_up x3, circle_cw x3, intended_up x4, double_fist_right x3, half_heart x3 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Prompts become draft labels; you confirm or correct them later in the annotation tool (Brief 016). During recording press M (missed), W (wrong), U (unsure) whenever you notice one |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P06 --id D016-06 --conditions "laptop camera, room light" --consent` |
| 21. Expected output | D016-06\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-06  →  'D016-06: ok' |
| 24. Estimated storage | about 563 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### D016-07  (High value; session A, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-07 |
| 2. Research objective | Both hands: the upward strokes and their returns with your OTHER hand (the engine must not depend on which hand scrolls). Protocol P01: Fast and slow upward finger strokes with the natural way back: the phase-lock material (a missed up whose return is read as down). |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 99 s (96 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (20 s) Swipe UP, then let the finger come back however it naturally does. 6 times, normal speed.<br>3. (4 s) Rest your hands normally (no gestures).<br>4. (20 s) Quick FLICKS up with the finger (wrist still). 6 times.<br>5. (4 s) Rest your hands normally (no gestures).<br>6. (20 s) SLOW, clear swipes up. 4 times.<br>7. (4 s) Rest your hands normally (no gestures).<br>8. (20 s) Scroll UP rhythmically as when skipping Shorts, 8 times in a row. |
| 16. Repetitions | intended_up x6, intended_up x6, intended_up x4, intended_up x8 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Prompts become draft labels; you confirm or correct them later in the annotation tool (Brief 016). During recording press M (missed), W (wrong), U (unsure) whenever you notice one |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P01 --id D016-07 --conditions "laptop camera, room light, other hand" --consent` |
| 21. Expected output | D016-07\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-07  →  'D016-07: ok' |
| 24. Estimated storage | about 507 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### D016-G1  (High value; session A, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-G1 |
| 2. Research objective | Gaze spatial accuracy (nine regions), still and moving head. Protocol G01: Known on-screen targets with raw face video: spatial accuracy ground truth. |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Face centred and fully visible, both eyes clear of glare; hands not needed |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 84 s (80 s of prompts + 4 s start and sync flashes) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (40 s) Look at each dot until it moves. Keep your head still.<br>2. (40 s) Same dots, now move your head slowly while looking at each dot. |
| 16. Repetitions | see the prompts |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Prompts become draft labels; you confirm or correct them later in the annotation tool (Brief 016). During recording press M (missed), W (wrong), U (unsure) whenever you notice one |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol G01 --id D016-G1 --conditions "laptop camera, room light" --consent --gaze-consent` |
| 21. Expected output | D016-G1\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json, gaze_calibration.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-G1  →  'D016-G1: ok' |
| 24. Estimated storage | about 430 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### D016-G2  (High value; session A, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-G2 |
| 2. Research objective | Gaze at distance, head rotation, look-away, eyes closed, off-video. Protocol G02: Look-away and eye-closure examples and two viewing distances. |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Face centred and fully visible, both eyes clear of glare; hands not needed |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 75 s (71 s of prompts + 4 s start and sync flashes) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (25 s) Lean back about 30 cm and look at each dot.<br>2. (10 s) Look AWAY from the screen (out of the window, at the desk).<br>3. (20 s) Keep looking at the centre dot and slowly turn your head left, right, up and down.<br>4. (6 s) Close your eyes.<br>5. (10 s) Look at the screen but OUTSIDE the video (corners, taskbar). |
| 16. Repetitions | see the prompts |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Prompts become draft labels; you confirm or correct them later in the annotation tool (Brief 016). During recording press M (missed), W (wrong), U (unsure) whenever you notice one |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol G02 --id D016-G2 --conditions "laptop camera, room light" --consent --gaze-consent` |
| 21. Expected output | D016-G2\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json, gaze_calibration.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-G2  →  'D016-G2: ok' |
| 24. Estimated storage | about 384 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### D016-N1  (Essential; session A, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-N1 |
| 2. Research objective | Ordinary activity with no commands intended (false-recognition exposure). hands busy in view: desk activity |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 |
| 7. Requested FPS | 30 |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 10 min (+3 s start) |
| 14. Exact movements | hands busy in view: desk activity |
| 15. Movement order | Do these in any order, at your own pace, each several times: type on the keyboard; pick up and use your phone; drink from a glass or cup; adjust headphones or glasses; touch your face and hair; talk with your hands (a phone call or explaining something aloud); reach for something on the desk; move or turn the chair; rest; open and close your hands without meaning anything |
| 16. Repetitions | Each activity at least twice; nothing intentionally gesture-like |
| 17. Speed variation | Natural, unhurried; do not avoid moves that look like gestures, that is what is being measured |
| 18. Natural reset | Not applicable |
| 19. Labelling method | No prompts: the whole recording is ordinary activity. Press M only if you did make an intended gesture by accident |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol N01 --minutes 10 --id D016-N1 --conditions "hands busy in view: desk activity" --consent` |
| 21. Expected output | D016-N1\ (folder) |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-N1 |
| 24. Estimated storage | about 3.0 GB |
| 25. Retake only if | Technical failures only (as above). Do not retake because the activity felt unnatural |

#### D016-S1  (Essential; session A, development)

| Field | Value |
|---|---|
| 1. Recording ID | D016-S1 |
| 2. Research objective | Natural Shorts scrolling in Live mode with real consequences: how the engine behaves in real use (phase-lock rate, return errors, missed commands). |
| 3. Dataset role | development |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (Settings > Camera, the default) |
| 7. Requested FPS | 30 (default) |
| 8. Actual FPS verification | Settings > Advanced > Research recording shows after stopping: 'N frames, D dropped, F fps (unique U fps)'. Accept **U >= 25** and D <= 1 % |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 10 minutes (Stop after: 10 minutes; it stops by itself) |
| 14. Exact movements | Scroll YouTube Shorts with gestures exactly as you normally would |
| 15. Movement order | Watch and scroll as you like: skip, go back, pause, like. No prompts |
| 16. Repetitions | Whatever you naturally do (usually 60-150 strokes in 10 minutes) |
| 17. Speed variation | Natural; do not slow down or exaggerate to help the app |
| 18. Natural reset | Natural |
| 19. Labelling method | Press Ctrl+Alt+M when a gesture was missed, Ctrl+Alt+W when the app did something you did not intend, Ctrl+Alt+U when unsure (system-wide shortcuts, like the emergency Ctrl+Alt+D; the REC sign lists them when they are active). Check once at the start: press Ctrl+Alt+U with the browser in front and look for 'MARKED' on the camera view. Every action and its result is recorded automatically. Annotated in Brief 016. |
| 20. PowerShell command | `.venv\Scripts\python.exe -m interactive_scrolling   (then in the app: Start camera; Settings > Advanced > Research recording: Folder E:\interactive_scrolling\research_recordings, Stop after 10 minutes, Use as 'Development data', Recording id D016-S1, tick the consent box, Start research recording; set Gesture control to Live; open Shorts in the paired browser)` |
| 21. Expected output | D016-S1\ (folder) |
| 22. Output directory | E:\interactive_scrolling\research_recordings (choose it once with Choose...; the default folder is on drive C:, which is nearly full) |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify D016-S1 |
| 24. Estimated storage | about 3.0 GB |
| 25. Retake only if | Technical failures only: browser not connected, camera stopped, recording stopped early by low disk space. A session full of misrecognitions is exactly the data needed: keep it |


## 6. Session B: validation (day 2, daylight L2, gaze under lamp L3, about 35 minutes)

Order:

1. V016-01, V016-02, V016-03.
2. 5 minutes' break.
3. V016-N1.
4. In the evening, with the desk lamp (L3): calibrate the eyes again in the app, close the
   app, then record V016-G1.

#### V016-01  (High value; session B, validation)

| Field | Value |
|---|---|
| 1. Recording ID | V016-01 |
| 2. Research objective | Validation of upward strokes in different light. Protocol P01: Fast and slow upward finger strokes with the natural way back: the phase-lock material (a missed up whose return is read as down). |
| 3. Dataset role | validation |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L2 daylight from the window, no lamp |
| 13. Exact duration | 99 s (96 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (20 s) Swipe UP, then let the finger come back however it naturally does. 6 times, normal speed.<br>3. (4 s) Rest your hands normally (no gestures).<br>4. (20 s) Quick FLICKS up with the finger (wrist still). 6 times.<br>5. (4 s) Rest your hands normally (no gestures).<br>6. (20 s) SLOW, clear swipes up. 4 times.<br>7. (4 s) Rest your hands normally (no gestures).<br>8. (20 s) Scroll UP rhythmically as when skipping Shorts, 8 times in a row. |
| 16. Repetitions | intended_up x6, intended_up x6, intended_up x4, intended_up x8 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | As development: drafts from prompts, confirmed in the annotation tool in Brief 016; M / W / U keys during recording |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P01 --id V016-01 --role validation --conditions "laptop camera, daylight" --consent` |
| 21. Expected output | V016-01\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify V016-01  →  'V016-01: ok' |
| 24. Estimated storage | about 507 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### V016-02  (High value; session B, validation)

| Field | Value |
|---|---|
| 1. Recording ID | V016-02 |
| 2. Research objective | Validation of down and horizontal strokes in different light. Protocol P02: Down, left and right with natural returns, both speeds. |
| 3. Dataset role | validation |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L2 daylight from the window, no lamp |
| 13. Exact duration | 89 s (86 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (20 s) Swipe DOWN, let the finger return naturally. 6 times.<br>3. (4 s) Rest your hands normally (no gestures).<br>4. (20 s) Scroll DOWN rhythmically, 6 times in a row.<br>5. (4 s) Rest your hands normally (no gestures).<br>6. (15 s) Swipe to YOUR LEFT, 5 times.<br>7. (4 s) Rest your hands normally (no gestures).<br>8. (15 s) Swipe to YOUR RIGHT, 5 times. |
| 16. Repetitions | intended_down x6, intended_down x6, intended_left x5, intended_right x5 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | As development: drafts from prompts, confirmed in the annotation tool in Brief 016; M / W / U keys during recording |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P02 --id V016-02 --role validation --conditions "laptop camera, daylight" --consent` |
| 21. Expected output | V016-02\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify V016-02  →  'V016-02: ok' |
| 24. Estimated storage | about 456 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### V016-03  (High value; session B, validation)

| Field | Value |
|---|---|
| 1. Recording ID | V016-03 |
| 2. Research objective | Validation of static gestures and candidates in different light. Protocol P05: Open palm and half-heart (existing), circles and double fists (Brief 016 research), and the ordinary hand movements they must not be confused with. |
| 3. Dataset role | validation |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L2 daylight from the window, no lamp |
| 13. Exact duration | 185 s (182 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (15 s) Show an OPEN PALM, hold one second, lower. 4 times.<br>3. (15 s) Show the HALF-HEART, hold, lower. 4 times.<br>4. (4 s) Rest your hands normally (no gestures).<br>5. (20 s) Draw CLOCKWISE circles with the FINGER, 4 times (natural circles).<br>6. (20 s) Draw COUNTER-CLOCKWISE circles with the FINGER, 4 times.<br>7. (20 s) Whole hand: CLOCKWISE circles, 3 times.<br>8. (20 s) Whole hand: COUNTER-CLOCKWISE circles, 3 times.<br>9. (4 s) Rest your hands normally (no gestures).<br>10. (20 s) RIGHT hand: open, close, open, close (a double fist). 4 times.<br>11. (20 s) LEFT hand: double fist, 4 times.<br>12. (20 s) Open and close your hands casually, as people do without meaning anything. |
| 16. Repetitions | open_palm x4, half_heart x4, circle_cw x4, circle_ccw x4, circle_cw x3, circle_ccw x3, double_fist_right x4, double_fist_left x4 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | As development: drafts from prompts, confirmed in the annotation tool in Brief 016; M / W / U keys during recording |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P05 --id V016-03 --role validation --conditions "laptop camera, daylight" --consent` |
| 21. Expected output | V016-03\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify V016-03  →  'V016-03: ok' |
| 24. Estimated storage | about 947 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### V016-G1  (Optional; session B, validation)

| Field | Value |
|---|---|
| 1. Recording ID | V016-G1 |
| 2. Research objective | Gaze accuracy under a desk lamp (lighting). Protocol G01: Known on-screen targets with raw face video: spatial accuracy ground truth. |
| 3. Dataset role | validation |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Face centred and fully visible, both eyes clear of glare; hands not needed |
| 12. Lighting | L3 evening: room light plus a desk lamp pointed at the wall or at your face from the front-side (not into the camera) |
| 13. Exact duration | 84 s (80 s of prompts + 4 s start and sync flashes) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (40 s) Look at each dot until it moves. Keep your head still.<br>2. (40 s) Same dots, now move your head slowly while looking at each dot. |
| 16. Repetitions | see the prompts |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | As development: drafts from prompts, confirmed in the annotation tool in Brief 016; M / W / U keys during recording |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol G01 --id V016-G1 --role validation --conditions "laptop camera, desk lamp" --consent --gaze-consent` |
| 21. Expected output | V016-G1\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json, gaze_calibration.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify V016-G1  →  'V016-G1: ok' |
| 24. Estimated storage | about 430 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### V016-N1  (High value; session B, validation)

| Field | Value |
|---|---|
| 1. Recording ID | V016-N1 |
| 2. Research objective | Ordinary activity with no commands intended (false-recognition exposure). hands busy in view: desk activity |
| 3. Dataset role | validation |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 |
| 7. Requested FPS | 30 |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L2 daylight from the window, no lamp |
| 13. Exact duration | 5 min (+3 s start) |
| 14. Exact movements | hands busy in view: desk activity |
| 15. Movement order | Do these in any order, at your own pace, each several times: type on the keyboard; pick up and use your phone; drink from a glass or cup; adjust headphones or glasses; touch your face and hair; talk with your hands (a phone call or explaining something aloud); reach for something on the desk; move or turn the chair; rest; open and close your hands without meaning anything |
| 16. Repetitions | Each activity at least twice; nothing intentionally gesture-like |
| 17. Speed variation | Natural, unhurried; do not avoid moves that look like gestures, that is what is being measured |
| 18. Natural reset | Not applicable |
| 19. Labelling method | No prompts: the whole recording is ordinary activity. Press M only if you did make an intended gesture by accident |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol N01 --minutes 5 --id V016-N1 --role validation --conditions "hands busy in view: desk activity" --consent` |
| 21. Expected output | V016-N1\ (folder) |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify V016-N1 |
| 24. Estimated storage | about 1.5 GB |
| 25. Retake only if | Technical failures only (as above). Do not retake because the activity felt unnatural |


## 7. Session C: independent evaluation (day 3, light L1, about 80 minutes with breaks)

**Do not watch, annotate or analyse any of these.** After each recording, only run its
`verify` command. A recording that does not verify must be reported, and needs a retake
(as `<id>-r2`). Order:

1. H016-01, H016-02, H016-03, H016-04, then 10 minutes' break.
2. H016-N1, H016-N2, then 5 minutes' break.
3. **Fresh eye calibration** in the app (Settings > Camera & Tracking > Eye tracking > Calibrate...). Close the
   app, then record H016-G1 and H016-G2.
4. H016-S1, the natural session in the app, set to "Independent evaluation (holdout)".

#### H016-01  (Essential; session C, holdout)

| Field | Value |
|---|---|
| 1. Recording ID | H016-01 |
| 2. Research objective | Independent evaluation of upward strokes and the phase lock. Protocol P01: Fast and slow upward finger strokes with the natural way back: the phase-lock material (a missed up whose return is read as down). |
| 3. Dataset role | holdout |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 99 s (96 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (20 s) Swipe UP, then let the finger come back however it naturally does. 6 times, normal speed.<br>3. (4 s) Rest your hands normally (no gestures).<br>4. (20 s) Quick FLICKS up with the finger (wrist still). 6 times.<br>5. (4 s) Rest your hands normally (no gestures).<br>6. (20 s) SLOW, clear swipes up. 4 times.<br>7. (4 s) Rest your hands normally (no gestures).<br>8. (20 s) Scroll UP rhythmically as when skipping Shorts, 8 times in a row. |
| 16. Repetitions | intended_up x6, intended_up x6, intended_up x4, intended_up x8 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Do NOT watch, annotate or analyse it. M / W / U keys during recording only. It is labelled once, after the Brief 016 candidate is frozen |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P01 --id H016-01 --role holdout --conditions "laptop camera, room light" --consent` |
| 21. Expected output | H016-01\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify H016-01  →  'H016-01: ok' |
| 24. Estimated storage | about 507 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### H016-02  (Essential; session C, holdout)

| Field | Value |
|---|---|
| 1. Recording ID | H016-02 |
| 2. Research objective | Independent evaluation of down and horizontal strokes. Protocol P02: Down, left and right with natural returns, both speeds. |
| 3. Dataset role | holdout |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 89 s (86 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (20 s) Swipe DOWN, let the finger return naturally. 6 times.<br>3. (4 s) Rest your hands normally (no gestures).<br>4. (20 s) Scroll DOWN rhythmically, 6 times in a row.<br>5. (4 s) Rest your hands normally (no gestures).<br>6. (15 s) Swipe to YOUR LEFT, 5 times.<br>7. (4 s) Rest your hands normally (no gestures).<br>8. (15 s) Swipe to YOUR RIGHT, 5 times. |
| 16. Repetitions | intended_down x6, intended_down x6, intended_left x5, intended_right x5 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Do NOT watch, annotate or analyse it. M / W / U keys during recording only. It is labelled once, after the Brief 016 candidate is frozen |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P02 --id H016-02 --role holdout --conditions "laptop camera, room light" --consent` |
| 21. Expected output | H016-02\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify H016-02  →  'H016-02: ok' |
| 24. Estimated storage | about 456 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### H016-03  (Essential; session C, holdout)

| Field | Value |
|---|---|
| 1. Recording ID | H016-03 |
| 2. Research objective | Independent evaluation of returns, reversal and recovery. Protocol P03: Distinguish a natural return from a deliberate opposite command; a deliberately missed first stroke and what happens next; the hand entering and leaving the picture. |
| 3. Dataset role | holdout |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 108 s (105 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (20 s) UP, pause one second, then a clear DOWN. Repeat 4 times.<br>3. (4 s) Rest your hands normally (no gestures).<br>4. (20 s) Make a SMALL, half-hearted up that should not count, then a real UP. 4 times.<br>5. (4 s) Rest your hands normally (no gestures).<br>6. (15 s) Bring your hand INTO the picture already moving up, 4 times.<br>7. (4 s) Rest your hands normally (no gestures).<br>8. (15 s) Swipe UP while your OTHER hand briefly passes in front of it, 3 times.<br>9. (4 s) Rest your hands normally (no gestures).<br>10. (15 s) Move your hand in and out of the picture without gestures. |
| 16. Repetitions | intended_up x4, ambiguous x4, intended_up x4, intended_up x3 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Do NOT watch, annotate or analyse it. M / W / U keys during recording only. It is labelled once, after the Brief 016 candidate is frozen |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P03 --id H016-03 --role holdout --conditions "laptop camera, room light" --consent` |
| 21. Expected output | H016-03\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify H016-03  →  'H016-03: ok' |
| 24. Estimated storage | about 553 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### H016-04  (High value; session C, holdout)

| Field | Value |
|---|---|
| 1. Recording ID | H016-04 |
| 2. Research objective | Independent evaluation of static gestures and the new candidates. Protocol P05: Open palm and half-heart (existing), circles and double fists (Brief 016 research), and the ordinary hand movements they must not be confused with. |
| 3. Dataset role | holdout |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 185 s (182 s of prompts + 3 s start) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (4 s) Rest your hands normally (no gestures).<br>2. (15 s) Show an OPEN PALM, hold one second, lower. 4 times.<br>3. (15 s) Show the HALF-HEART, hold, lower. 4 times.<br>4. (4 s) Rest your hands normally (no gestures).<br>5. (20 s) Draw CLOCKWISE circles with the FINGER, 4 times (natural circles).<br>6. (20 s) Draw COUNTER-CLOCKWISE circles with the FINGER, 4 times.<br>7. (20 s) Whole hand: CLOCKWISE circles, 3 times.<br>8. (20 s) Whole hand: COUNTER-CLOCKWISE circles, 3 times.<br>9. (4 s) Rest your hands normally (no gestures).<br>10. (20 s) RIGHT hand: open, close, open, close (a double fist). 4 times.<br>11. (20 s) LEFT hand: double fist, 4 times.<br>12. (20 s) Open and close your hands casually, as people do without meaning anything. |
| 16. Repetitions | open_palm x4, half_heart x4, circle_cw x4, circle_ccw x4, circle_cw x3, circle_ccw x3, double_fist_right x4, double_fist_left x4 |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Do NOT watch, annotate or analyse it. M / W / U keys during recording only. It is labelled once, after the Brief 016 candidate is frozen |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P05 --id H016-04 --role holdout --conditions "laptop camera, room light" --consent` |
| 21. Expected output | H016-04\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify H016-04  →  'H016-04: ok' |
| 24. Estimated storage | about 947 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### H016-G1  (High value; session C, holdout)

| Field | Value |
|---|---|
| 1. Recording ID | H016-G1 |
| 2. Research objective | Independent gaze evaluation after a fresh calibration (never used for fitting). Protocol G01: Known on-screen targets with raw face video: spatial accuracy ground truth. |
| 3. Dataset role | holdout |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Face centred and fully visible, both eyes clear of glare; hands not needed |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 84 s (80 s of prompts + 4 s start and sync flashes) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (40 s) Look at each dot until it moves. Keep your head still.<br>2. (40 s) Same dots, now move your head slowly while looking at each dot. |
| 16. Repetitions | see the prompts |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Do NOT watch, annotate or analyse it. M / W / U keys during recording only. It is labelled once, after the Brief 016 candidate is frozen |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol G01 --id H016-G1 --role holdout --conditions "laptop camera, room light" --consent --gaze-consent` |
| 21. Expected output | H016-G1\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json, gaze_calibration.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify H016-G1  →  'H016-G1: ok' |
| 24. Estimated storage | about 430 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### H016-G2  (High value; session C, holdout)

| Field | Value |
|---|---|
| 1. Recording ID | H016-G2 |
| 2. Research objective | Independent gaze evaluation of distance, rotation, look-away and closure. Protocol G02: Look-away and eye-closure examples and two viewing distances. |
| 3. Dataset role | holdout |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (the default) |
| 7. Requested FPS | 30 (the default; this webcam delivers 30 at most, measured) |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Face centred and fully visible, both eyes clear of glare; hands not needed |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 75 s (71 s of prompts + 4 s start and sync flashes) |
| 14. Exact movements | As prompted on screen, step by step (the list below is exactly what the window shows) |
| 15. Movement order | 1. (25 s) Lean back about 30 cm and look at each dot.<br>2. (10 s) Look AWAY from the screen (out of the window, at the desk).<br>3. (20 s) Keep looking at the centre dot and slowly turn your head left, right, up and down.<br>4. (6 s) Close your eyes.<br>5. (10 s) Look at the screen but OUTSIDE the video (corners, taskbar). |
| 16. Repetitions | see the prompts |
| 17. Speed variation | Your own natural speeds. Where a prompt says fast, slow, rhythmic or relaxed, do that; otherwise do not try to please the app |
| 18. Natural reset | Let the hand return the way it naturally does after each stroke. Do not hold it still or hide the return to help the app |
| 19. Labelling method | Do NOT watch, annotate or analyse it. M / W / U keys during recording only. It is labelled once, after the Brief 016 candidate is frozen |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol G02 --id H016-G2 --role holdout --conditions "laptop camera, room light" --consent --gaze-consent` |
| 21. Expected output | H016-G2\ (folder) with meta.json, video_000.avi, frames.jsonl, events.jsonl, manifest.json, gaze_calibration.json |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify H016-G2  →  'H016-G2: ok' |
| 24. Estimated storage | about 384 MB |
| 25. Retake only if | Only for a technical failure: camera did not start or froze, unique fps < 25 or > 1 % dropped, your hand mostly outside the picture, the wrong protocol, an interruption (doorbell, someone walks in). Never because the app missed gestures. Keep the failed take (never delete it) and record the retake with the id plus -r2 |

#### H016-N1  (Essential; session C, holdout)

| Field | Value |
|---|---|
| 1. Recording ID | H016-N1 |
| 2. Research objective | Ordinary activity with no commands intended (false-recognition exposure). hands busy in view: desk activity |
| 3. Dataset role | holdout |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 |
| 7. Requested FPS | 30 |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 10 min (+3 s start) |
| 14. Exact movements | hands busy in view: desk activity |
| 15. Movement order | Do these in any order, at your own pace, each several times: type on the keyboard; pick up and use your phone; drink from a glass or cup; adjust headphones or glasses; touch your face and hair; talk with your hands (a phone call or explaining something aloud); reach for something on the desk; move or turn the chair; rest; open and close your hands without meaning anything |
| 16. Repetitions | Each activity at least twice; nothing intentionally gesture-like |
| 17. Speed variation | Natural, unhurried; do not avoid moves that look like gestures, that is what is being measured |
| 18. Natural reset | Not applicable |
| 19. Labelling method | No prompts: the whole recording is ordinary activity. Press M only if you did make an intended gesture by accident |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol N01 --minutes 10 --id H016-N1 --role holdout --conditions "hands busy in view: desk activity" --consent` |
| 21. Expected output | H016-N1\ (folder) |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify H016-N1 |
| 24. Estimated storage | about 3.0 GB |
| 25. Retake only if | Technical failures only (as above). Do not retake because the activity felt unnatural |

#### H016-N2  (Essential; session C, holdout)

| Field | Value |
|---|---|
| 1. Recording ID | H016-N2 |
| 2. Research objective | Ordinary activity with no commands intended (false-recognition exposure). hands mostly out of view: talking, phone below the desk, leaning back |
| 3. Dataset role | holdout |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 |
| 7. Requested FPS | 30 |
| 8. Actual FPS verification | At the end the script prints 'N frames written, D dropped, F fps (unique U fps, R exact repeats)'. F is measured from the real frame times (not requested); U counts only new images. Accept **U >= 25** and D <= 1 % of N. If U is lower the camera is repeating frames (usually too little light): add light and record again |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 10 min (+3 s start) |
| 14. Exact movements | hands mostly out of view: talking, phone below the desk, leaning back |
| 15. Movement order | Do these in any order, at your own pace, each several times: type on the keyboard; pick up and use your phone; drink from a glass or cup; adjust headphones or glasses; touch your face and hair; talk with your hands (a phone call or explaining something aloud); reach for something on the desk; move or turn the chair; rest; open and close your hands without meaning anything |
| 16. Repetitions | Each activity at least twice; nothing intentionally gesture-like |
| 17. Speed variation | Natural, unhurried; do not avoid moves that look like gestures, that is what is being measured |
| 18. Natural reset | Not applicable |
| 19. Labelling method | No prompts: the whole recording is ordinary activity. Press M only if you did make an intended gesture by accident |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_record_015.py --protocol N01 --minutes 10 --id H016-N2 --role holdout --conditions "hands mostly out of view: talking, phone below the desk, leaning back" --consent` |
| 21. Expected output | H016-N2\ (folder) |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify H016-N2 |
| 24. Estimated storage | about 3.0 GB |
| 25. Retake only if | Technical failures only (as above). Do not retake because the activity felt unnatural |

#### H016-S1  (Essential; session C, holdout)

| Field | Value |
|---|---|
| 1. Recording ID | H016-S1 |
| 2. Research objective | Natural Shorts scrolling in Live mode with real consequences: how the engine behaves in real use (phase-lock rate, return errors, missed commands). |
| 3. Dataset role | holdout |
| 4. Camera | Integrated laptop webcam (camera index 0, Media Foundation) |
| 5. Connection method | Built in; nothing to connect. Close other apps that use the camera (Teams, Zoom, Camera app). |
| 6. Requested resolution | 1280x720 (Settings > Camera, the default) |
| 7. Requested FPS | 30 (default) |
| 8. Actual FPS verification | Settings > Advanced > Research recording shows after stopping: 'N frames, D dropped, F fps (unique U fps)'. Accept **U >= 25** and D <= 1 % |
| 9. Camera position | Laptop on the desk in front of you, screen tilted so the camera looks at your face and chest; nothing in front of the lens |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 10 minutes (Stop after: 10 minutes; it stops by itself) |
| 14. Exact movements | Scroll YouTube Shorts with gestures exactly as you normally would |
| 15. Movement order | Watch and scroll as you like: skip, go back, pause, like. No prompts |
| 16. Repetitions | Whatever you naturally do (usually 60-150 strokes in 10 minutes) |
| 17. Speed variation | Natural; do not slow down or exaggerate to help the app |
| 18. Natural reset | Natural |
| 19. Labelling method | Press Ctrl+Alt+M when a gesture was missed, Ctrl+Alt+W when the app did something you did not intend, Ctrl+Alt+U when unsure (system-wide shortcuts, like the emergency Ctrl+Alt+D; the REC sign lists them when they are active). Check once at the start: press Ctrl+Alt+U with the browser in front and look for 'MARKED' on the camera view. Every action and its result is recorded automatically. Not watched or annotated before the freeze. |
| 20. PowerShell command | `.venv\Scripts\python.exe -m interactive_scrolling   (then in the app: Start camera; Settings > Advanced > Research recording: Folder E:\interactive_scrolling\research_recordings, Stop after 10 minutes, Use as 'Independent evaluation (holdout)', Recording id H016-S1, tick the consent box, Start research recording; set Gesture control to Live; open Shorts in the paired browser)` |
| 21. Expected output | H016-S1\ (folder) |
| 22. Output directory | E:\interactive_scrolling\research_recordings (choose it once with Choose...; the default folder is on drive C:, which is nearly full) |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify H016-S1 |
| 24. Estimated storage | about 3.0 GB |
| 25. Retake only if | Technical failures only: browser not connected, camera stopped, recording stopped early by low disk space. A session full of misrecognitions is exactly the data needed: keep it |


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

#### I016-01  (Optional; session A (optional), development)

| Field | Value |
|---|---|
| 1. Recording ID | I016-01 |
| 2. Research objective | Camera comparison: the same upward strokes filmed at 60 fps by the iPhone and at 30 fps by the laptop (record together with D016-01) |
| 3. Dataset role | development |
| 4. Camera | iPhone main (1x) rear camera, or the front camera if you prefer to see yourself; same one for all three |
| 5. Connection method | None while recording: the iPhone records on its own (offline). Afterwards copy the .MOV to the PC with the cable (File Explorer > Apple iPhone > Internal Storage > DCIM) and import it (command) |
| 6. Requested resolution | 1080p HD (Settings > Camera > Record Video) |
| 7. Requested FPS | 60 (same setting); the import reports the real rate from the file's own timestamps |
| 8. Actual FPS verification | The import prints 'N frames, F fps measured from the file's timestamps'. Accept F >= 50 |
| 9. Camera position | Phone in a stand or leaning against something stable just above or beside the laptop camera, landscape, looking at you from roughly the same angle; do not hold it |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 106 s (start the phone, then the laptop recording; stop the phone after the laptop finishes) |
| 14. Exact movements | The laptop protocol P01 runs at the same time; the phone simply films it |
| 15. Movement order | Start the phone recording; start the laptop command; when 'Get ready' appears, CLAP once clearly in front of both cameras; perform the protocol; stop the phone after the laptop window says Done |
| 16. Repetitions | As the protocol |
| 17. Speed variation | As the protocol |
| 18. Natural reset | As the protocol |
| 19. Labelling method | The laptop take's labels transfer to the phone video through the clap / flash alignment (Brief 016) |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_import_015.py "<path to the copied .MOV>" --id I016-01 --protocol P01 --camera "iPhone, 1080p60" --conditions "same sitting as the laptop take" --consent` |
| 21. Expected output | I016-01\ (folder); the original .MOV stays where you copied it |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify I016-01 |
| 24. Estimated storage | about 2.3 GB for the imported copy (1080p60 is about 4x the 720p30 rate) plus the original .MOV (about 0.1-0.2 GB per minute) |
| 25. Retake only if | Phone fell or moved, the clap is not visible to both cameras, or the phone stopped. The laptop take still counts on its own |

#### I016-02  (Optional; session A (optional), development)

| Field | Value |
|---|---|
| 1. Recording ID | I016-02 |
| 2. Research objective | Camera comparison for circles and double fists (record together with D016-05) |
| 3. Dataset role | development |
| 4. Camera | iPhone main (1x) rear camera, or the front camera if you prefer to see yourself; same one for all three |
| 5. Connection method | None while recording: the iPhone records on its own (offline). Afterwards copy the .MOV to the PC with the cable (File Explorer > Apple iPhone > Internal Storage > DCIM) and import it (command) |
| 6. Requested resolution | 1080p HD (Settings > Camera > Record Video) |
| 7. Requested FPS | 60 (same setting); the import reports the real rate from the file's own timestamps |
| 8. Actual FPS verification | The import prints 'N frames, F fps measured from the file's timestamps'. Accept F >= 50 |
| 9. Camera position | Phone in a stand or leaning against something stable just above or beside the laptop camera, landscape, looking at you from roughly the same angle; do not hold it |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Head at the top third; your gesturing hand fully visible at chest height and when raised in front of your shoulder; check in the window's live view before the first prompt |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 192 s (start the phone, then the laptop recording; stop the phone after the laptop finishes) |
| 14. Exact movements | The laptop protocol P05 runs at the same time; the phone simply films it |
| 15. Movement order | Start the phone recording; start the laptop command; when 'Get ready' appears, CLAP once clearly in front of both cameras; perform the protocol; stop the phone after the laptop window says Done |
| 16. Repetitions | As the protocol |
| 17. Speed variation | As the protocol |
| 18. Natural reset | As the protocol |
| 19. Labelling method | The laptop take's labels transfer to the phone video through the clap / flash alignment (Brief 016) |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_import_015.py "<path to the copied .MOV>" --id I016-02 --protocol P05 --camera "iPhone, 1080p60" --conditions "same sitting as the laptop take" --consent` |
| 21. Expected output | I016-02\ (folder); the original .MOV stays where you copied it |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify I016-02 |
| 24. Estimated storage | about 4.1 GB for the imported copy (1080p60 is about 4x the 720p30 rate) plus the original .MOV (about 0.1-0.2 GB per minute) |
| 25. Retake only if | Phone fell or moved, the clap is not visible to both cameras, or the phone stopped. The laptop take still counts on its own |

#### I016-03  (Optional; session A (optional), development)

| Field | Value |
|---|---|
| 1. Recording ID | I016-03 |
| 2. Research objective | Camera comparison for gaze (record together with D016-G1) |
| 3. Dataset role | development |
| 4. Camera | iPhone main (1x) rear camera, or the front camera if you prefer to see yourself; same one for all three |
| 5. Connection method | None while recording: the iPhone records on its own (offline). Afterwards copy the .MOV to the PC with the cable (File Explorer > Apple iPhone > Internal Storage > DCIM) and import it (command) |
| 6. Requested resolution | 1080p HD (Settings > Camera > Record Video) |
| 7. Requested FPS | 60 (same setting); the import reports the real rate from the file's own timestamps |
| 8. Actual FPS verification | The import prints 'N frames, F fps measured from the file's timestamps'. Accept F >= 50 |
| 9. Camera position | Phone in a stand or leaning against something stable just above or beside the laptop camera, landscape, looking at you from roughly the same angle; do not hold it |
| 10. Camera distance | About 50-70 cm from your eyes to the screen (your normal scrolling distance; an arm's length minus a hand) |
| 11. Framing | Face fully visible |
| 12. Lighting | L1 ordinary room light (ceiling light on, curtains as usual) |
| 13. Exact duration | 90 s (start the phone, then the laptop recording; stop the phone after the laptop finishes) |
| 14. Exact movements | The laptop protocol G01 runs at the same time; the phone simply films it |
| 15. Movement order | Start the phone recording; start the laptop command; the protocol's white sync flash at the start and end aligns the two videos; perform the protocol; stop the phone after the laptop window says Done |
| 16. Repetitions | As the protocol |
| 17. Speed variation | As the protocol |
| 18. Natural reset | As the protocol |
| 19. Labelling method | The laptop take's labels transfer to the phone video through the clap / flash alignment (Brief 016) |
| 20. PowerShell command | `.venv\Scripts\python.exe scripts\research_import_015.py "<path to the copied .MOV>" --id I016-03 --protocol G01 --camera "iPhone, 1080p60" --conditions "same sitting as the laptop take" --consent` |
| 21. Expected output | I016-03\ (folder); the original .MOV stays where you copied it |
| 22. Output directory | E:\interactive_scrolling\research_recordings |
| 23. Verification | .venv\Scripts\python.exe scripts\research_dataset_015.py verify I016-03 |
| 24. Estimated storage | about 1.9 GB for the imported copy (1080p60 is about 4x the 720p30 rate) plus the original .MOV (about 0.1-0.2 GB per minute) |
| 25. Retake only if | Phone fell or moved, the clap is not visible to both cameras, or the phone stopped. The laptop take still counts on its own |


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
