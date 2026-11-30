# Shared Feed — Brief 013, M97

Goal: both participants of a Doomscroll Together session watch the same Short, each in their
own app, without the Host's screen being retransmitted.

## 1. Policy findings (official sources, read 29 Nov 2026)

Quoted verbatim unless marked *[summary]*. *[summary]* lines come from a model-extracted
summary of the part of the Developer Policies page past what was read verbatim. They are
**not verified** and must be checked before any public release.

**YouTube Terms of Service** (Brief 012 reading): users may not "transmit, broadcast" content.
Embedding "through the embeddable YouTube player" is allowed. So the Host's picture of YouTube
must not be sent to the Guest (Studio media sends the *camera*, never the browser), and each
participant has to play the video from YouTube.

**Required Minimum Functionality** (developers.google.com/youtube/terms/required-minimum-functionality),
bound in by Developer Policies III.C.1: "API Clients must also comply with the Requirements for
Minimum Functionality".

* Size: "Embedded players must have a viewport that is at least 200px by 200px."
* Overlays: "You must not display overlays, frames, or other visual elements in front of any
  part of a YouTube embedded player, including player controls." and "you must not use
  overlays, frames or other visual elements to obscure any part of an embedded player".
* Player changes: "You must not make changes to the YouTube player that are not explicitly
  described by the API documentation."
* Autoplay: "an API Client must not initiate an automatic playback until the player is
  visible and more than half of the player is visible on the page or screen." and "A page or
  screen must not have more than one YouTube player that automatically plays content
  simultaneously."
* Mouseovers: "You must not use mouseovers or touch events on a YouTube player to initiate any
  action on the user's behalf".
* Identity: API Clients using the embedded player "must provide identification through the
  HTTP Referer request header."

**Developer Policies** III.C.1: "API Clients must not place any limitations on the YouTube
functionality required by the RMF." *[summary]* III.I.4 do not "remove, obscure, alter, or
disable any links that appear in YouTube players". III.I.5 do not "modify, interfere with,
replace, or block advertisements". III.I.6 do not "modify, build upon, or block any portion or
functionality of a YouTube player". III.E.1.1.a do not "download, import, backup, cache, or
store copies of YouTube audiovisual content". Synchronised watching with several users: **not
addressed** in what was read.

**IFrame Player API** (iframe_api_reference, player_parameters): `playVideo`, `pauseVideo` and
`seekTo` are documented functions. "A playback only counts toward a video's official view count
if it is initiated via a native play button in the player." With `enablejsapi=1`, "you should
always specify your domain as the origin parameter value."

**Shorts** are not mentioned in any of these pages. Embedding a Short by its video id worked
for every public Short tried (below).

## 2. Decision

**Host-authoritative playback state, official embedded player on the Guest.**

* The Host keeps watching in their browser. The extension already knows the Short's id and
  whether it is paused, and now also its position.
* With the Host's explicit agreement (checkbox "Let my friend play the same Short from
  YouTube", **off by default, this session only**), the Co-op session sends the approved Guest
  one signed message per change and a heartbeat every 2 s:
  `{"type": "feed", "rev", "video": id | null, "paused", "t"}`. Nothing else is sent: no
  picture, sound, title or URL.
* The Guest opens "Watch the same Short here". The app plays that id **from YouTube** in the
  official IFrame player (Qt WebEngine) and follows play, pause and position. It seeks only when
  more than 1.5 s apart.

Rules the implementation keeps (`ui/embedded_player.py`):

| Rule | How |
|---|---|
| No overlay in front of the player | gaze, effects and status are beside or below the player, never over it |
| Viewport at least 200 × 200 | minimum widget size 225 × 400 |
| No player changes beyond the API | only `loadVideoById`, `playVideo`, `pauseVideo`, `seekTo`, `stopVideo`; YouTube controls shown (`controls=1`) |
| Autoplay only when visible, one player | one player per window; nothing is started while the window is hidden or minimised |
| Client identification | the player page is served from `http://127.0.0.1:<port>`, so the Referer identifies the client; `origin` is set |
| No caching or retransmission | the player streams from YouTube; the app stores nothing |
| No mouseover actions | none |
| Starts muted | `mute=1`; the Guest unmutes with YouTube's own control |

Rejected alternatives:

* **Sending the Host's browser picture**: retransmission, forbidden by the Terms.
* **Drawing gaze or effects over the embedded player**: forbidden by the RMF overlay rule.
  The Brief 012 heatmap overlay stays on the app's own preview and never on an embedded
  player.
* **Automating the Guest's own browser to the same URL**: new website automation, outside the
  brief.

## 3. Prototype results (this computer, real YouTube)

`scripts/prototype_embedded_player_013.py` (`reports/b13/embedded_player.json`), 5 public
Shorts, one 405 × 720 player:

| Measure | Result |
|---|---|
| Played embedded | 5/5 (no error 101 / 150 / 153) |
| Load to "ready" | 0.37–1.77 s (the first includes starting WebEngine) |
| Load to first "playing" | 0.65–2.17 s |
| `pauseVideo` until paused | 0.033–0.038 s |
| `playVideo` until playing | 0.276–0.304 s |
| `seekTo(2.0)`, read after 0.5 s | 2.34–2.42 s (it plays on) |
| Process memory while playing | 367–378 MB (app process) and 555–768 MB with the WebEngine processes |
| CPU while playing | 0.5–3.7 % of the machine |

Widget check (`reports/b13/embedded_player_widget.json`): it follows play and pause, switches
to a second Short, and stops when the Host stops sharing.

Automated tests: `tests/integration/test_shared_feed.py` (8 tests: message validation and
ordering, Host to Guest over a real loopback session, nothing before approval, the Host's
agreement, panel controls, commands to the player, error messages, the fallback without
WebEngine).

## 4. Status and limits

* **Prototype, development runs only.** The Windows package excludes Qt WebEngine
  (`packaging/interactive_scrolling.spec`). Including it adds a large runtime (about 346 MB of
  WebEngine files in the PySide6 install) and needs a packaging decision. Without it the Guest
  is told to keep using screen sharing.
* **Not verified on two computers.** One computer and loopback only.
* Sync is approximate: the position heartbeat is every 2 s and the tolerance is 1.5 s. Ads,
  unavailable or age-restricted videos, and region differences are handled only as "player
  error N" messages.
* View counts: a scripted start does not count as a view (quoted above). This is accepted for
  a prototype and must be reviewed before a public release.
* A legal and policy review of III.I is required before public distribution (the *[summary]*
  lines above).

## 5. Brief 014 update (0.14.0b1)

### Policy review, second pass (read 2026-11-30)

Read in full: the **Required Minimum Functionality** page, the **YouTube API Services Terms of
Service**, the WebView2 SDK licence and Microsoft's WebView2 distribution page. The
**Developer Policies** page was again returned verbatim only up to III.D.2; III.E, III.F, III.G
and III.I were available only as a summary. **The policy review is therefore still not
complete**: those sections must be read in full by a person before any public release.

New findings that change the architecture:

* **Client identification (RMF, verbatim):** "API Clients that use the YouTube embedded player
  (including the YouTube IFrame Player API) must provide identification through the `HTTP
  Referer` request header." For desktop apps: "set the `Referer` by adding it as an HTTP
  Header", e.g. "`CoreWebView2HttpRequestHeaders.SetHeader`". The domain "must be your
  application identifier ("app ID") that is registered with the store". For Windows outside a
  store: "Use only the `Name` attribute" of the package identity. Also "Failure to comply with
  these requirements might result in reduced functionality". **Our player is identified only by
  `http://127.0.0.1:<port>`.** That is not the documented format. Fixing it needs an
  application identity (for example MSIX packaging), which is a Director decision. Until then
  the Shared Feed stays a **development feature**.
* **"WebView Type": "use one of the OS-provided WebView types when available."** On Windows
  that is WebView2, which supports the decision below.
* **One autoplaying player per screen (RMF, verbatim):** "A page or screen must not have more
  than one YouTube player that automatically plays content simultaneously." **Dual Feed (two
  feeds playing side by side) conflicts with this as designed**: at most one feed may start
  automatically, and the other needs the user's own play action.
* *[summary]* III.I.9: no "background player". The WebView2 player pauses when minimized.
* No rule on synchronized or multi-user viewing was found in any page read. Advertising: only
  "modify, interfere with, replace, or block advertisements" (*[summary]* III.I.5). Our sync
  only calls the documented `playVideo`, `pauseVideo` and `seekTo` on the Guest's own player.
  **How a sync seek behaves while the Guest's player shows an ad was not observed** (no ad
  appeared in any run). Before release it must be confirmed that the sync never skips an ad,
  for example by not seeking while the player reports an ad.

### Player engine: WebView2 (see `WEBVIEW2_VS_WEBENGINE.md`)

The Guest's player runs in Microsoft Edge WebView2 in a separate process: about 4 MB instead
of about 300 MB, and the frozen build plays. It seeks when more than 0.6 s from the Host,
with no second seek within 2 s.

### Synchronization (one computer; real Guest player, **simulated Host timeline**)

`scripts/measure_shared_feed_014.py`, two runs with different Shorts
(`reports/b14/shared_feed_sync2.json`, `..._sync3.json`):

| Measure | Run 1 | Run 2 |
|---|---|---|
| First playing after the first share (cold player start) | 4.0 s | 4.0 s |
| Host pause → Guest paused | 0.73 s | 0.76 s |
| Host resume → Guest playing | 0.99 s | 0.78 s |
| Host video change → Guest playing the new video | 0.50 s | 0.53 s |
| Position error while both play, median / p95 | 0.11 / 1.56 s | 0.17 / 0.35 s |
| Position error max (during a Host seek or change) | 11.6 s | 11.6 s |
| Session traffic Host → Guest | 127 B/s | 131 B/s |

The first version (1.5 s tolerance) left a steady 1.15 s offset (`shared_feed_sync.json`).
**Not measured:** two computers, a real Host browser as the timeline, advertisements (none
appeared in these runs), region and age restrictions, reconnect recovery with a real player.

## Brief 015.2 (M139): speed following, measured with the real player

Setup: `scripts/measure_shared_feed_014.py`. A scripted Host timeline, now with a 1.5× phase,
drives the real WebView2 player on the Guest side over a loopback TLS session. This is one
computer, not two.

* The Guest's player follows the Host's speed within about 1 s and reports 1.5× back.
* Position error:
  * at 1×: median 170 ms; p90 1.84 s, dominated by the moment the video changes;
  * at 1.5×: median 380 ms; about 330 ms once steady after one correction. That is inside
    the 0.6 s seek tolerance (fixed delays scale with the speed).

It remains a **development feature** until the application identity exists
(`PLAYER_IDENTITY_015.md`).
