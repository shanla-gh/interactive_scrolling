# Camera and temporal pipeline (Brief 016A, M154)

## 1. Real vs nominal frame rate

| Source | Delivered | Unique | Method | Light |
|---|---|---|---|---|
| Brief 015 (`CAMERA_COMPATIBILITY_015.md`) | 30 fps | 30 fps, no repeats | 160×90 downscale equality | daytime |
| Brief 015.2 (`CV_RESEARCH_LAB_015.md` §11) | 29.8 fps | **15.1 fps** (89 of 180 frames repeats); live benchmark 15.2 | max grey difference ≤ 2 / 160×90 downscale equality | evening room light, 23:20 |
| Brief 016A | – | – | **bit-exact, full resolution** (`cve/camera_truth.py`) | **not measured**: the webcam was not opened |

Not overstated: the 015.2 methods are approximate. A downscaled-equal or "max difference ≤ 2"
frame is very likely a driver repeat (new sensor frames carry noise everywhere), but a heavily
denoised still scene in low light could also pass. The 15 fps figure is **plausible, not
confirmed by an exact method**. Brief 016A did not open the webcam: the Director was not
present, and capturing the room without them conflicts with the brief's capture rule.

What 016A changed so the question is answered by the first 016B recording:

* every processed frame carries an exact `repeat` flag; research recordings store it;
* Diagnostics → Tracking show driver-reported, delivered and unique fps, the repeat share,
  the longest repeat run, frame intervals and approximate brightness, with a padding hint;
* the guide's pilot already gates on unique fps (≥ 25, otherwise add light).

## 2. Frame representation and scheduling

* The capture thread reads, timestamps (`perf_counter_ns`, plus the driver sample time when
  available) and offers the frame to a **latest-value mailbox of two**; the processing thread
  takes the newest. When processing falls behind, outdated frames are skipped (counted as
  dropped), so latency stays bounded instead of growing.
* Repeated frames are still processed. Dropping them would change recognition timing (the
  motion analyser's velocities assume real elapsed time between processed frames); the lab can
  now measure the effect instead (`dup15`).
* Optional modules receive a read-only view after hand tracking, at most 15 times a second.

## 3. Measured cost of frame truth

| | per frame (1280×720) |
|---|---|
| new frame | 0.10 ms median |
| exact repeat (full compare) | 0.32 ms median |
| differs only in the last byte (worst case) | 0.28 ms median |

On the capture thread at 30 fps: at most about 1 % of a frame interval.

## 4. Frame-rate experiment preparation (M158)

Prepared, not run on real video (none exists yet):

* `cve_lab.py --degrade fps20,fps15,drop10,jitter,dup15` replays recordings at reduced rates by
  **dropping** frames — never by interpolating new ones (an interpolated frame would be an
  invented observation);
* `dup15` replaces every other frame with an exact copy of the previous one: what a camera
  padding to 30 fps delivers. On the development recordings production scored 136 / 201
  (recorded rate: 143; true 15 fps: 132);
* 60 fps material can only come from the iPhone imports (the laptop camera offers 30 fps at
  most); `research_analyze_015.py --unique-frames` measures imported files.

The comparison for 016B: the same annotated movements at recorded, 15 fps (thinned) and
padded rates, per style (rhythm, flick with dwell).

## 5. Diagnostics, not calibration

Brightness is the mean grey level of a strided sample of the frame: an approximate indicator,
not a lux reading. No light level is claimed from it.
