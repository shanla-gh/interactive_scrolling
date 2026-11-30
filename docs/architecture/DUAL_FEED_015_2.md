# Dual Feed: evidence-based redesign (Brief 015.2, M145)

Status: **redesigned, not implemented.** I recommend not building it in this run. The reasons
come from the measurements and the platform rules, not from lack of time.

## What the Brief 012 design assumed

The Brief 012 design assumed two Shorts feeds visible side by side, mine and my friend's,
both playing. Gestures act on one explicitly selected feed (`gesture_target`).

## What the evidence says

| Evidence | Consequence |
|---|---|
| YouTube Required Minimum Functionality (read in full, PLAYER_IDENTITY_015): autoplay only when the player is more than 50 % visible, and **never two autoplaying players at once**. | Two feeds that both play contradict the rule. One of them must not play. |
| Developer Policies III.C.2 (summary): playback actions must be user-initiated. The brief adds: "Do not assume that one initial manual click permanently authorizes subsequent automatic playback." | Switching which feed plays must be an explicit act each time. It cannot be a standing permission. |
| The brief: no captured YouTube video or audio may be sent to the other participant. | My friend's feed can only be shown by playing the same video id **from YouTube on my computer**, in the official player. This is the Shared Feed path. |
| Measured Shorts behaviour on youtube.com (M138): Shorts loop; there is no `ended` event and no auto-advance. | A paused or not-playing second feed does not drift by itself. It only changes when its owner scrolls. |
| Shared Feed measured sync: 1× median 170 ms; 1.5× median 380 ms. | Following a second feed works technically, but only as a second official player. |
| Missing application identity. | Every additional embedded player inherits "might result in reduced functionality". |

## Recommended redesign: Focus and Glance

1. **One player plays at a time** (the focus): my own browser feed, or my friend's feed in the
   Shared Feed player.
2. **The other feed is a glance**: legitimately available metadata of the friend's current
   Short (its id, and later title and author from a permitted metadata source), with no
   embedded player and no cropped or hidden player. If nothing is known, the glance is empty.
3. **Switching focus is always explicit**: a click or a dedicated gesture, every time. The
   newly focused player starts; the previously focused one pauses. There is never a moment
   with two players playing.
4. **Gestures act on the focused feed only** (`gesture_target` with the focused feed
   selected). Like stays local (never remote). There is no desktop or browser control of the
   other person.

This keeps the social value ("what is my friend watching right now?") within the one-player
rule. It reuses the Shared Feed player, the action registry, `FeedHistory` and `gesture_target`.

## Why not now

* **Platform.** It still depends on the application identity, like the Shared Feed and Watch
  Studio. Building a third embedded-player feature on the same unresolved question adds
  risk without new evidence.
* **Overlap.** Watch Studio (M144) now covers watching together with a shared queue, and
  the Shared Feed covers following a friend's Shorts. Focus and Glance mostly merges these two.
* **Evidence first.** Two physical computers have not been tested with the Shared Feed or
  Watch Studio. The Focus and Glance switching latency should be measured on real
  networks before it is designed in detail.

**Recommendation:** revisit after the application identity is resolved and after one
two-computer session with the Shared Feed and Watch Studio.
