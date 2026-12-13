# Watch Studio (Brief 015.2, M144)

Status: **implemented as a development feature**. It works end to end on this computer with the
real official player. Like the Shared Feed, it is limited by the missing YouTube application
identity (PLAYER_IDENTITY_015): the official player may offer reduced functionality until the
app is identified, and two physical computers have not been tested together.

## What it is

The window has a **Doomscroll / Watch** capsule at the top. It is separate from the theme, the
presentation mode and Off / Test / Live. Switching never starts live control.

Watch replaces the Short stage with Watch Studio:

* paste a YouTube link or video id (only `youtube.com` / `youtu.be` links are accepted);
* a shared queue;
* playback buttons;
* the session's permissions.

Each computer plays the video **from YouTube**, in the official embedded player, in its own
16:9 window (WebView2 player process, at least 480 × 300). The app never draws over the player,
never captures it and never sends video or audio to the other person. Only queue and playback
state travel, inside the encrypted, approved session.

## Rules

| Rule | Where |
|---|---|
| **Host-authoritative.** The Host's (or the solo user's) queue and player are the truth. The Host repeats its playback state every second; the Guest's player follows it (video, paused, position, rate). | `watch/controller.py` |
| **Queue permissions.** The approved Brief 012 rules (`QueueRules`), the single source: both add; everyone removes their own pending entries; the Host removes any pending entry and reorders; the Guest does so only with the Host's "My friend can remove entries and reorder" permission. The playing video and past entries cannot be removed. | `watch/queue.py` → `studio/permissions.py` |
| **Playback permission.** A Guest's play / pause / seek / next request is applied only while the Host allows shared control (the same explicit Host switch as the Shared Feed). Without it, the request is ignored. | `WatchController._on_incoming` |
| **End of the queue.** Playback stops ("The queue has ended."). Nothing unrelated or suggested is ever chosen. | `WatchController._on_player` |
| **Gestures.** The approved fixed routing (Brief 012 `SINGLE_VIDEO` / `QUEUE` tables): right / left seek ±10 s, open palm plays or pauses, up / down change the queued video in Queue mode only, and half-heart does nothing. Recognition is unchanged: only the meaning changes, through the action registry. These actions are never offered in the gesture-mapping settings. | `actions/registry.mapping_for` |
| **Messages.** `watch` messages are accepted only after approval. They have a fixed set of operations, a cap of 20 per second, and the unchanged 2 KB message limit. A full queue (25 entries) fits in one message. The Guest validates every state (ids, sizes, revision order). | `coop/session.py`, `watch/queue.parse_state` |
| **Session end.** A Guest that leaves stops following: its player closes and its own queue is its own again. | `WatchController.sync_session` |

## Verification

* `tests/unit/test_watch_studio.py`:
  * link parsing;
  * queue permissions;
  * message size;
  * gesture routing;
  * a Host and a Guest controller wired together (follow, requests, permission off/on, end of queue, single mode, leaving).
* `tests/integration/test_watch_window.py`:
  * the capsule in the real window;
  * live control untouched by switching;
  * an open-palm gesture pausing the video;
  * the user's mapping restored in Doomscroll.
* `tests/integration/test_coop_watch.py`: real encrypted session (approval required, full queue crosses, unknown operations refused).
* Real official player (wide window, public standard video):
  * playing after 3.9 s;
  * a seek to 60 s read back as 63.5 s four seconds later.

**Not verified:**

* two physical computers;
* long sessions;
* age-restricted or embedding-disabled videos (the player shows YouTube's own error; the queue does not skip automatically);
* behaviour with an application identity.

## Not included

* No chat in the Watch layout (M146 is a separate P2).
* No webcam panels.
* No thumbnails in the queue (the queue shows ids and who added them; titles would need a metadata call this brief does not add).

## Brief 016A: embedding the player in the Studio (M163 study)

Today the official player runs in a WebView2 child process with its own window: robust (a
browser failure never reaches the camera or gesture pipeline) but not part of the Studio
layout. Options to put it inside the Studio:

| Option | Assessment |
|---|---|
| Re-parent the player process's window into the Studio (`SetParent` across processes) | **rejected**: a fragile window hack (focus, input queues, DPI and z-order problems across processes) |
| Keep the separate window but move it with the Studio panel (owner window + geometry sync) | possible; moderately fragile (moving, snapping, DPI changes, minimise) |
| Qt WebEngine widget | embeds naturally, but about +300 MB to the package (`WEBVIEW2_VS_WEBENGINE.md`) |
| **Host WebView2 in process** (Microsoft's documented Win32 hosting: a `CoreWebView2Controller` whose parent is a Qt widget's window, on Qt's main thread) | **feasible** — probe below; recommended for a 016B prototype |

Probe (`scripts/probe_webview2_hosting_016.py`, local page, no network, no YouTube): with the
WebView2 SDK pywebview already ships (no new dependency), runtime 159.0.4402.55, a controller
was created inside a 480×300 Qt widget in **1.09 s**, a page navigated successfully, and the
controller followed a resize of the widget. Qt's own event loop delivered WebView2's callbacks.

Not yet verified: the official YouTube player in the hosted controller; keyboard focus moving
between Qt and the page; DPI changes and multiple monitors; the browser process failing
(`ProcessFailed`) while hosted; .NET start-up cost inside the app process (today the CLR is
loaded only in the player process); the frozen build.

Recommendation: a 016B prototype behind a setting, the separate window kept as the fallback
(and as the automatic fallback when hosting fails). Nothing in the app uses hosting today.
