# Watch Studio, Dual Feed and communication: future architecture (Brief 012, M89)

This is preparation, not implementation. The rules below exist as tested functions in
`integrations/studio/permissions.py`, so the future authoritative session controller
enforces them (hiding a button is not a permission). No UI shows them.

## Dual Feed (CP 89.1)

- **Feeds.** Each feed is a `FeedId(owner, source)`. Each owner grants or revokes remote control of their own feed.
- **Gestures.**
  - A gesture targets **one** explicitly selected feed: `gesture_target` returns `None` when two feeds exist and none is selected. One gesture never acts on both feeds.
- **Gaze and heatmaps.** Tied to the feed's id (the Short-context counter of Brief 011 becomes per feed).
- **Audio.** Video-audio levels are per feed (a later audio mixer).
- **Excluded.** Remote likes and desktop control stay excluded, as in the Lite session.
- **Prerequisite.** A permitted way to show a feed (see DOOMSCROLL_STUDIO.md, Shared Feed). Dual Feed inherits the same platform question.

## Watch Studio (CP 89.2–89.4)

- **Layout.** A central 16:9 player, the two webcam panels of Doomscroll Studio, and an expandable text chat.
- **Queue.**
  - Both participants add videos.
  - At the end of the queue playback stops; no suggested content is opened.
- **Queue permissions** (`QueueRules`; all Guest grants off by default):

  | Action | Host | Guest | Guest with permission |
  |---|---|---|---|
  | Add a video | yes | yes | yes |
  | Remove own pending entry | yes | yes | yes |
  | Remove another's pending entry | yes | no | yes (`manage_queue`) |
  | Reorder | yes | no | yes (`manage_queue`) |
  | Play / pause, seek, skip, return | yes | no | yes (`playback`) |
  | Manage permissions | yes | no | no |

- **Gesture mappings** (`watch_action`):

  | Gesture | Single video | Queue |
  |---|---|---|
  | Swipe up | – | next queued video (single-video behaviour when none is left) |
  | Swipe down | – | previous video |
  | Swipe right | forward 10 s | forward 10 s |
  | Swipe left | back 10 s | back 10 s |
  | Open palm | Play / Pause | Play / Pause |
  | Half-heart | – | – |

The Doomscroll mappings are unchanged.

- **The workspace switch.** The two-position Doomscroll / Watch switch exists as a component (`ui/sliding_toggle.py`, `WORKSPACES`). It is not shown anywhere until Watch Studio works.

## Communication (CP 89.5)

| Feature | Where it fits | Notes |
|---|---|---|
| Text chat | a new signed message type on the Co-op session (2 KB limit; rate limited; plain text only) | the cheapest; no new transport |
| Voice | WebRTC (Opus, echo cancellation, noise suppression, DTLS-SRTP) next to or replacing the JPEG channel | the reason to adopt WebRTC (MEDIA_TRANSPORT.md) |
| Mute, push-to-talk, per-person volume, separate video volume | local mixer settings; mute is enforced at capture, not only in the UI | – |

**No microphone is opened in this brief.** That needs a separate approval.
