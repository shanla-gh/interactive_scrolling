# Gaze heatmap (Brief 011)

`gaze/heatmap.py` (data), `ui/gaze_layer.py` (drawing), `ui/gaze_controller.py` (feeding,
resets). Display only, kept in memory only, never stored or uploaded.

## What it shows

Where the **estimate** placed your gaze on the current Short (or recently), weighted by time.
It does not show attention or interest. A Short moves, so the heatmap cannot say which object
was looked at; it is a picture of positions on the video frame. Its blur matches the measured
error, so it never looks sharper than the estimate is.

## Accumulation

* A grid of 27 x 48 cells over the 9:16 Short. Each observation adds its **duration** (time
  since the previous observation, capped at 0.2 s so a pause does not create a hot spot) as a
  Gaussian kernel centred on the point. Frame rate therefore does not change the result
  (15 vs 30 observations per second: identical shares).
* Kernel width (sigma) = the error relative to the Short measured by your accuracy check
  (at least 0.08 of the Short's size; 0.15 before a check). The vertical sigma is scaled by
  9/16 so the spread is round on the Short.
* Only observations that are tracking **and** inside the Short count. Outside the Short, low
  quality, no face, blinks and stale estimates add nothing (they still advance time).
* Kept apart: your heatmap (`heat_local`) and your friend's (`heat_remote`).

## Modes and resets

| Mode | Behaviour |
|---|---|
| Current Short (default) | Starts again when the **verified** Short changes: the browser reports the preview tab's video id; the app keeps only a salted hash of it in memory (`YouTubeStatus.preview_short`) and resets on a change. A Short change is never guessed from gestures or picture changes. |
| Recent | Never resets on its own; older viewing fades with a 20 s half-life. |

*Reset heatmap* (Settings -> Eye tracking) clears both at any time. Changing the mode resets.
Without a verified Short (no browser, preview stopped) the heatmap accumulates under "no
Short"; any change between a verified Short and "no Short" also starts it again in
current-Short mode, so two Shorts that cannot be told apart are never mixed.

## Combined heatmap (Doomscroll Together)

Each participant's map is first normalized to a share of their own viewing time (sums to 1),
then the two are averaged. A participant who was observed longer, or whose computer sends
more observations, does not dominate: 60 s of one person and 6 s of the other count 50 / 50
(`benchmark_heatmap.py`). Views: *Mine*, *My friend's*, *Combined (each of us counts equally)*.

## Drawing

The normalized grid is coloured (transparent -> blue -> green -> yellow -> orange -> red;
densities below 12 % of the peak are not drawn, so the Short is not tinted everywhere) and
scaled smoothly over the Short's rectangle with the user's opacity (10-90 %, default 55 %).
The image is rebuilt only when the data changed (version counter) and costs about 0.09 ms
(27 x 48 cells, vectorized); drawing the layer costs 0.6-1.3 ms median at 1080 x 1920.

## Limits

* Accuracy: the heatmap is only as good as the estimate; with a fixation error of about 0.15
  of the Short's size (simulation), it can separate top / middle / bottom and left / right
  halves, not small objects. Real accuracy is unmeasured.
* The guest sees the host's Short through screen sharing with an unknown delay; positions are
  ignored for 1.5 s after a Short change, and remote positions older than 1 s are dropped.
