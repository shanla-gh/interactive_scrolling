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
