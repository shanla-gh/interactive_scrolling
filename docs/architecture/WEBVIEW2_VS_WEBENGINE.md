# Shared Feed player: WebView2 vs Qt WebEngine (Brief 014, CP 110.2)

Both play the official YouTube IFrame player from the same local page (`http://127.0.0.1`,
`origin` set, YouTube controls, muted start, nothing drawn over it). Measured on this computer
(Windows 11, Microsoft Edge WebView2 Runtime 158.0.4370.45 installed by Windows), 5 public
Shorts each, one 405 × 720 player.

| | **Microsoft Edge WebView2** (pywebview 6.2.1) | Qt WebEngine (PySide6 6.10.3) | External browser |
|---|---|---|---|
| Shorts played (official player) | 5/5 | 5/5 | – (Host's own browser) |
| Load → first playing | 0.78–3.1 s (first includes engine start) | 0.65–2.2 s | – |
| `pauseVideo` → paused | 0.022–0.024 s | 0.033–0.038 s | – |
| `playVideo` → playing | 0.27–0.30 s | 0.28–0.30 s | – |
| `seekTo(2)`, read after 0.5 s | 2.45–2.47 s | 2.34–2.42 s | – |
| Memory while playing (all processes) | 0.80–0.90 GB (8 processes) | 0.56–0.77 GB | – |
| CPU while playing (share of machine) | 0.7–1.3 % | 0.5–3.7 % | – |
| **Package size** | **+about 4 MB** (pywebview, pythonnet, clr_loader, WebView2 SDK DLLs): 378 → 383 MB unpacked | **+about 300 MB** (666 MB unpacked, 279 MB zip in the first 0.13 build) | 0 |
| Runtime on the user's computer | Evergreen WebView2 Runtime: part of Windows 11; Microsoft: "the vast majority of Windows 10 devices have the WebView2 Runtime installed already" (some do not; the installer can ship Microsoft's bootstrapper) | bundled | the user's browser |
| Security updates | the runtime updates with Windows / Edge | only with a new app release | the browser |
| Integration | own window and message loop → **separate process** (controlled over a token-authenticated loopback socket) | a Qt widget inside the app | none |
| Player identification (Referer) | can set headers (`CoreWebView2HttpRequestHeaders.SetHeader`, named by the RMF for desktop apps) - not yet used | page-origin Referer only | YouTube's own site |
| Licences | pywebview BSD-3-Clause; pythonnet MIT; clr_loader MIT; bottle MIT; proxy_tools MIT; WebView2 SDK: Microsoft BSD-3-Clause-form licence permitting redistribution | LGPL (Qt) | – |
| Frozen-build check | **passed**: `InteractiveScrolling.exe --shared-feed-player` connects in 2.1 s, plays in 5.6 s from cold | not packaged | – |

## Decision

**WebView2 is the Shared Feed player** (0.14.0b1). It plays as well as Qt WebEngine, adds
about 4 MB instead of about 300 MB, and receives browser security updates from Windows. Qt
WebEngine stays a fallback where it is installed (development). If neither is available, the
Guest is told to use screen sharing.

The cost is a second process and a second window: the player is not embedded in the Studio
centre panel. Embedding a WebView2 controller into a Qt widget (HWND hosting) is possible but
was not built in this brief.

## Open (policy)

The RMF asks desktop apps to identify themselves with a `Referer` whose domain is the
application's identifier. For Windows apps outside a store, that is the `Name` of the package
identity. The app has no package identity yet (it is not an MSIX package), so the player is
identified only by its local page origin (`http://127.0.0.1:<port>`). This is **not the
documented format**. It needs a decision on packaging and identity (`SHARED_FEED.md`).
