# Eye calibration, accuracy check and gaze recording (Brief 011)

Where you look on the screen is **estimated** from the webcam. It is passive: it is drawn on
the Short (and, if you both agree, shown to a friend) and never controls anything. The
estimate needs a calibration for you, your screen and your camera.

## Before you start

* Camera running (Studio), your face well lit from the front, no strong light behind you.
* Sit as you normally watch. The camera should be on top of the screen, roughly centred.
* Glasses are fine; note them in a recording (`--note glasses`).

## 1. Calibrate (about 25 seconds)

Settings -> Eye tracking -> **Calibrate...**

1. A dark full-screen window shows 9 dots one after another. Look at each dot until it moves.
2. The last dot stays in the centre: keep looking at it and slowly move your head left and
   right, up and down, a little nearer and further (about 3 s).
3. The result box says how usable the calibration is. Its number is an estimate from the
   calibration dots themselves (each dot left out in turn), not an independent accuracy.

Esc cancels at any time. If too few observations were usable (for example eyes closed, face
turned away, poor light), the calibration is refused and says why.

The calibration is saved for this screen and camera. It stops being used, with a message,
when the screen arrangement, resolution, scaling or camera changes; then calibrate again.
*Delete calibration* removes it.

## 2. Accuracy check (about 35 seconds)

Run it from the result box or Settings -> Eye tracking -> **Accuracy check...**. 21 dots in a
random order: 12 points that were not calibration points (including near the corners) and 9
inside the area of the Short. Keep the Short where it normally is (the check uses its current
position). The result lists:

| Figure | Meaning |
|---|---|
| Fixation median / p90 (px) | error of the average estimate per dot |
| Per observation median (px) | error of single estimates (larger, noise) |
| Share of the diagonal | the error relative to the screen size |
| Region accuracy (3 x 3 screen) | how often the right ninth of the screen was hit |
| Inside the Short: error and 3 x 3 region | the figures that matter for the gaze point and heatmap |
| Tracking availability | share of the time with a usable estimate |

The heatmap's blur is set from the Short-relative error of your last check.

## 3. Use it

Settings -> Eye tracking -> **On the Short**: *Gaze point*, *Gaze trail*, *Heatmap*,
*Gaze point and heatmap* or *Off*; heatmap opacity, trail length, and whether the heatmap
covers the current Short or the recent past. When you look outside the Short, it says
"Gaze: outside the video"; without a usable estimate, the point disappears.

## 4. Diagnostic recording for the next gaze brief (about 3 minutes)

Close the app first (one program can use the camera). In PowerShell in the repository:

```powershell
.venv\Scripts\python.exe scripts\record_gaze.py --note "no glasses, desk lamp"
```

A full-screen window with a red frame (recording) guides you through:

1. calibration: 9 dots, then the centre dot while slowly moving your head;
2. evaluation: 12 other dots in a random order;
3. corners: 4 dots near the corners;
4. transitions: follow a dot jumping left and right;
5. head moves, eyes fixed: keep your eyes on the centre dot while turning and moving your head;
6. blinks: look at the dot and blink several times;
7. look away: look away from the screen, then back at the dot (return);
8. distance: lean back about 20 cm, then lean in.

Esc stops early and saves what was recorded (marked incomplete). When the window closes, the
command prints the file location in PowerShell, for example `recordings\gaze\gaze_20261130_101500_a1b2c3.json`. It contains plain
numbers only (iris offsets, eye openness, head angles, face position and size, the quality
decision, the dot position); never images, landmarks or video. It is never overwritten and
never committed.

Evaluate it:

```powershell
.venv\Scripts\python.exe scripts\evaluate_gaze_recording.py recordings\gaze\gaze_<id>.json --json reports\gaze_<id>_evaluation.json
```

The calibration part fits the estimators (physical ray, affine); every other part only
scores them: evaluation and corner errors (per observation and per fixation, region
accuracy), how fast the filtered point reaches a new dot, the error while the head moves with
fixed eyes, the share of blinks rejected, how often looking away still produced a point on the
screen, the time to return, and the error when leaning back or in.

Several recordings (for example with and without glasses, day and evening light) make the
next optimization possible. Keep them local; share the evaluation output, not the recording,
if you prefer.

## Privacy

Calibration stores a few model numbers and aggregate figures (`gaze_calibration.json` in
`%LOCALAPPDATA%\interactive_scrolling`). Gaze points, trails and heatmaps stay in memory.
Nothing is uploaded. See `docs/architecture/PRIVACY_AND_SECURITY.md`.
