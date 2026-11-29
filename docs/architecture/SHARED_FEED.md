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

Automated tests: `tests/integration/test_shared_feed.py` (9 tests: message validation and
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
