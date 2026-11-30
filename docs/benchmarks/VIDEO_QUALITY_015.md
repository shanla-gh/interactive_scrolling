# Video quality — Brief 015 (M118)

The Director reported poor YouTube picture quality in the app. There are two different
playback paths, measured separately on this computer (Windows 11, 125 % display scaling,
Microsoft Edge with the real extension, real public Shorts).

## A. Solo live preview (tab capture → app): **the quality loss was here**

`scripts/measure_video_quality_015.py` measures the pixel chain
(`reports/b15/quality_*.json`; screenshots with YouTube content stay in
`screenshots/brief015/quality/`, git-ignored).

| Step | 0.14 (baseline) | 0.15 `auto` (new default) | 0.15 `high` | 0.15 `performance` |
|---|---|---|---|---|
| YouTube source stream (`videoWidth × videoHeight`) | 720 × 1280 | 720 × 1280 | 720 × 1280 | 608 × 1080 (another Short) |
| Browser paints the Short (device px) | 494 × 878 | 494 × 878 | 494 × 878 | 494 × 878 |
| Tab capture | whole viewport ≤ 1280 × 720 | viewport at device size (≤ 2560 × 1440) | ≤ 3840 × 2160 | ≤ 1280 × 720 |
| **Frames the app receives** | **354 × 630** | **474 × 842** | 474 × 842 | 356 × 633 |
| JPEG quality / median frame size | 0.72 / 27 KB | 0.85 / 69 KB | 0.92 / 62 KB | 0.72 / 34 KB |
| App paints at (device px) | 474 × 842 | 474 × 842 | 474 × 842 | 474 × 842 |
| **Upscaling by the app** | **1.34×** | **1.0×** | 1.0× | 1.33× |
| Received rate | 29.5 fps | 30.5 fps | 29.5 fps | 23.5 fps |
| Transport (crop + encode + loopback), median | 4.5 ms | 6.7 ms | 7.9 ms | 4.5 ms |

**Where quality was lost:**
1. The tab capture was limited to 1280 × 720 *for the whole browser viewport* (1590 × 998
   device px here). The Short therefore arrived with only 72 % of the linear resolution the
   browser itself paints.
2. JPEG quality was 0.72.
3. The app scaled the smaller frame up by 1.34× to fill the preview.

**Fix:** the app now tells the extension, through a new optional `preview_config` message on
the preview connection, three things:
* the height it actually paints (device pixels);
* the viewport's device-pixel size (from the extension's own window report), used as the
  capture size;
* the JPEG quality for the chosen profile.

The extension connects first, then captures at that size, and applies height and quality
changes live (for example on window resize). An older app sends no configuration, and the
extension then keeps the 0.14 values. Extension version 0.6.2.

**Setting** (Settings → Browser → Live preview → *Preview quality*):
* `auto` (default): frames as tall as painted;
* `high`: higher JPEG quality and a larger capture limit;
* `performance`: the 0.14 values.

It is labelled as changing **only the app's copy of the tab**, never the quality YouTube
streams.

**Not established:** a sharpness score. A Laplacian-variance comparison against a DevTools
screenshot of the Short was implemented. Its values are not comparable between runs (each run
plays a different random Short), and the reference's pixel scale is uncertain (the ratio stays
below 1 even at equal sizes), so it is not used as evidence. Pixel counts and the removed
upscaling are the measured improvement. A side-by-side visual check by the Director is in the
validation checklist.

**Unchanged:** the source stream itself (YouTube chose 720p for a player painted at about
494 × 878 device px). This is YouTube's adaptive choice in the user's browser; the app does not
and must not force it.

## B. Shared Feed player (WebView2)

The official IFrame player in WebView2 (`reports/b15/webview2_quality.json`, one Short):

| Player window (logical px) | Player (CSS px) | `getPlaybackQuality()` |
|---|---|---|
| 405 × 760 (default) | 391 × 723 | `hd720` |
| 540 × 1000 | 526 × 844 (limited by the screen height) | `large` (480p) |
| 720 × 1300 | 706 × 844 | `large` |

All levels up to `hd2160` were listed as available. The player chooses adaptively; the
larger windows reported a *lower* level in this run (network and adaptive behaviour, one
sample each). The IFrame API offers no supported way to force a quality (`setPlaybackQuality`
has no effect), so the app does not try. The user can pick a quality in YouTube's own player
menu (controls are shown). Device scale factor 1.25 is applied by WebView2 (the player renders
at device resolution).

## C. App rendering

The preview is painted with smooth (bilinear) scaling into the 9:16 frame. With `auto`, no
scaling is needed at a stable window size. After a resize, the next frames already arrive at
the new height.

---

## Brief 015.2 (M138): perceptual comparison, and whether the complaint is addressed

Brief 015 counted pixels. Pixel count is not perceived quality, so Brief 015.2 compared
pictures. `scripts/measure_video_quality_015.py --paused` does this:

1. It pauses the Short, so the browser shows one constant frame.
2. It takes the frame the app received.
3. It takes the browser's own picture of the same Short area at device resolution
   (`Page.captureScreenshot`).
4. It compares both at the size the app displays: SSIM and PSNR on luminance, with the best
   alignment within ±3 px.

As a third, independent reference, it also draws the decoded video frame from the paused
`<video>` element into a canvas.

| Profile | Runs | SSIM vs the browser's picture | PSNR | Frames received | JPEG | Rate |
|---|---|---|---|---|---|---|
| performance (identical to the 0.14 pipeline) | 3 | 0.90 – 0.94 | 25.7 – 27.8 dB | 354 × 630 (upscaled 1.33×) | 30 – 53 KB | 20 – 30 fps |
| **auto (the 0.15 default)** | 11 | **0.957 – 0.980** (median 0.972) | 25.8 – 31.9 dB | as painted (470 × 834) | 52 – 69 KB | 26 – 30 fps |
| high | 3 | 0.977 – 0.982 | 28.7 – 31.5 dB | as painted | 59 – 133 KB | 23 – 30 fps |

Different random Shorts in each run cause the spread. Each comparison is the same frame on
both sides.

**Result.**

* The default preview is measurably closer to what the browser shows than the 0.14
  pipeline: about 0.04 SSIM, with no upscaling.
* `high` adds a little (about 0.01) for about twice the bytes and, at times, a lower rate.
* The three profiles are kept: Automatic (default), High, Performance. A fourth "Balanced"
  profile would sit between Automatic and Performance with no measurable purpose, so it was
  not added (the brief asks for meaningful settings only).
* The setting still says that it changes only the app's copy, never YouTube's stream.

**A measurement artifact found and removed.** The first runs showed 4 of 21 comparisons
failing badly (SSIM 0.3–0.6). The app's frame was magnified and anchored at the top-left. The
decoded-frame reference showed that the browser's picture was right and the app's frame was
the odd one. The cause was the order of the measurement: `Page.captureScreenshot` with a
`scale` re-renders the page for a moment, and the frame fetched *after* it could come from
that temporary rendering. With the app's frame taken first, 11 of 11 valid runs matched (one
further run produced no result). The preview pipeline itself was correct. This also explains
the inconsistent "sharpness ratio" Brief 015 had to discard, whose reference was additionally
captured at CSS rather than device scale.

**Is the Director's complaint addressed?** For the app's own preview of the browser, the
measured gap has been closed as far as this pipeline can close it. For the source, no: YouTube
still chooses the stream for the size of the player in the browser (720p for a player painted
at about 490 × 880 device pixels). A larger browser window, or YouTube's own quality menu, is
the only legitimate way to get more, and the app does not force it. Whether the result
*looks* good enough is a human judgement, and remains in the validation checklist.

**WebView2 Shared Feed player** (unchanged since Brief 015): it plays YouTube's official
embedded player. Its stream is YouTube's adaptive choice for the player window size, and it
can be raised only by making the window larger. There is no supported way to force a
resolution, and none is attempted.
