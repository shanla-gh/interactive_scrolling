# Camera compatibility: Brief 015 (M129)

Status: **research preparation**. The integrated webcam of this computer was measured. No
iPhone was connected and no third-party camera software was installed (the brief rules that
out for this run). Everything about iPhones below is either a desk-research finding, marked
as unverified, or a path verified with a generated stand-in file.

## 1. Measuring a camera

`scripts/benchmark_camera_015.py` opens a camera through OpenCV, applies a requested mode, and
measures what actually arrives. Frames are analysed in memory and never stored.

| Measured | How |
|---|---|
| delivered and **unique** fps | a frame identical to the previous one (160×90 downscale) is a repeat; virtual cameras often repeat frames to fill a nominal rate |
| arrival interval median / p95 / max | `perf_counter_ns` at `read()` return (host arrival) |
| late share | share of intervals over 1.5 × the *requested* period |
| driver interval | Media Foundation sample time (`CAP_PROP_POS_MSEC`); a driver timestamp, **not** optical latency |
| hand-model inference | MediaPipe hand landmarker on the delivered frame (`--inference`, first 60 frames) |
| CPU and memory | process CPU share of the whole machine; resident memory |
| image indicators | mean brightness (0–255) and median frame-to-frame difference of a still scene (a rough noise / gain indicator) |

What it cannot measure: optical capture latency (light hitting the sensor → frame in Python)
needs an external reference, such as an LED blinking in view with a known clock. Host arrival
times say nothing about it, and no latency claim is made here.

Commands (tested 2026-11-30):

```powershell
.venv\Scripts\python.exe scripts\benchmark_camera_015.py --discover
.venv\Scripts\python.exe scripts\benchmark_camera_015.py --index 0 --backend msmf --inference --seconds 5 --json reports\b15\camera_benchmark_msmf.json
.venv\Scripts\python.exe scripts\benchmark_camera_015.py --index 0 --backend dshow --modes 1280x720@30,1280x720@60 --seconds 5 --json reports\b15\camera_benchmark_dshow.json
```

## 2. Integrated webcam: measured (2026-11-30, one run per mode, 5 s each)

Discovery found one device (index 0), reachable through both Media Foundation and DirectShow.

| Backend | Requested | Driver claims | Delivered | fps (unique) | Interval median / p95 / max ms | Driver interval | Inference median / p95 ms | CPU % |
|---|---|---|---|---|---|---|---|---|
| MSMF | 1280×720 @30 | 1280×720 @30 | 1280×720 | 29.95 (30.15) | 32.1 / 47.8 / 53.1 | 33.33 | 8.7 / 9.3 | 1.9 |
| MSMF | 1280×720 @60 | 1280×720 @30 | 1280×720 | 29.90 (30.10) | 32.1 / 47.9 / 50.9 | 33.33 | 14.2 / 22.3 | 2.0 |
| MSMF | 1920×1080 @30 | 1280×720 @30 | 1280×720 | 27.59 (27.79) | 31.4 / 62.9 / 78.4 | 33.33 | 24.4 / 48.3 | 4.7 |
| MSMF | 640×480 @30 | 640×480 @30 | 640×480 | 29.96 (30.16) | 31.6 / 47.1 / 48.8 | 33.33 | 13.2 / 29.1 | 1.5 |
| DirectShow | 1280×720 @30 | 1280×720 @30 | 1280×720 | 30.05 (30.25) | 32.2 / 46.8 / 50.9 | – | – | 0.9 |
| DirectShow | 1280×720 @60 | 1280×720 **@60** | 1280×720 | 30.03 (30.23) | 32.1 / 47.7 / 52.3 | – | – | 0.7 |

(The unique fps is slightly above the delivered fps because it counts the first frame,
which delivered fps leaves out. The difference is counting, not extra frames.)

Findings:

* **The webcam delivers 30 fps at most.** A 60 fps request yields 30 unique frames per second
  on both backends. DirectShow *claims* 60 when asked, so the claimed rate is not evidence.
* **A 1080p request yields 720p.** The driver reports 1280×720 and that is what arrives, at a
  slightly lower and less regular rate.
* No repeated frames: the webcam is not padding its rate.
* The driver sample interval is a constant 33.33 ms while host arrival varies (p95 ≈ 48 ms).
  The host-side jitter comes from reading and scheduling, not from the sensor clock.
* The inference times differ by mode partly because of order and warm-up effects (single run,
  first 60 frames). They are for orientation only; `PERFORMANCE_015.md` has the controlled
  figures.
* For Computer Vision Evolution data from this camera: **1280×720 at 30 fps, Media
  Foundation**, which is also the application default. Requesting more gains nothing and
  costs regularity.

Raw JSON: `reports/b15/camera_devices.json`, `camera_benchmark_msmf.json`,
`camera_benchmark_dshow.json` (local, not committed).

## 3. iPhone options (research only; nothing installed)

Windows 11 has a built-in "connected camera" feature (Phone Link / Link to Windows) that
turns a phone into a webcam, but published descriptions say it supports **Android only**.
macOS's Continuity Camera is not available on Windows. An iPhone therefore reaches this
computer as a live camera only through third-party software, or as recorded files.

| Route | What it needs | What reportedly limits it (unverified) | Fit for research |
|---|---|---|---|
| **A. Record on the iPhone, import the file** | the iPhone's Camera app; copy the `.mov` to the PC (cable, AirDrop-free routes such as the Photos import, or a cloud folder the Director already uses) | none for capture; the file is HEVC with variable frame rate | **Best first step.** No driver, no subscription, true 60 fps and slow-motion modes, no USB/Wi-Fi latency in the frames. Offline only: no live engine output. |
| B. Camo (Reincubate) | Camo app on iPhone + Camo Studio on Windows (installs a virtual camera driver) | free tier reported as limited to 720p; higher modes need a subscription | live comparison possible; needs the Director's approval for the driver |
| C. iVCam (e2eSoft) | iVCam app + Windows client (virtual camera driver) | free tier reported to watermark; high frame rates advertised | as B; a watermark corrupts research frames, so the paid tier would be needed |
| D. DroidCam (Dev47Apps; also on iOS) | app + Windows client (virtual camera driver) | free tier reported at 640×480, HD behind Pro | as B; free resolution too low for fine finger motion |

Sources consulted (store listings and third-party reviews, read as summaries; not verified on
hardware): App Store listings for Camo, iVCam and DroidCam; DroidCam help FAQ
(droidcam.app/help); Windows Insider blog and press coverage of the Android "connected
camera" feature (2024–2025).

### Route A is verified with a stand-in

iPhone videos are typically HEVC in a QuickTime container, and often with variable frame
rate. `tests/integration/test_research_video_import.py` generates such a clip with ffmpeg:
HEVC tagged `hvc1`, 60 fps, then 30 fps. The test checks that the research importer:

* decodes it;
* keeps every frame's own presentation time (matches ffprobe within 2 ms, no resampling);
* can simulate a lower rate on the real timestamps.

The importer never converts a video to 30 fps (the brief's rule). Lower-rate comparisons are
explicit simulations (`thin(fps=...)`).

Not yet verified (needs a real iPhone file in Brief 016):

* real iPhone metadata, such as rotation, HDR and Dolby Vision;
* slow-motion files (120 / 240 fps), which may store a playback-rate edit list;
* whether the HDR-to-SDR conversion of the decoder changes landmark quality.

### Virtual cameras are measurable

Any route B–D appears to Windows as an extra camera index. `benchmark_camera_015.py
--discover` lists it, and a benchmark run reveals repeated frames
(`possible_virtual_or_repeating`) and the true unique rate. A virtual camera's driver
timestamps describe the bridge, not the iPhone sensor.

## 4. Recommendation for Brief 016

1. Start with **route A**. Record the same protocol on the iPhone (1080p, 60 fps, locked
   focus and exposure if possible) and on the webcam (720p30), in the same sitting.
   Analyse both offline with the same frozen engine. This answers "does a better camera
   help?" without installing anything.
2. Only if route A shows a material improvement, ask the Director to approve one bridge
   (B or C) for a live comparison. Run the benchmark on it first: unique fps, repeats,
   added delay against a blinking-LED reference.
3. Keep the integrated webcam as the baseline and the product default. A product that
   needs an iPhone and a paid bridge is a different product.
