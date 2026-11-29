# Doomscroll Studio (Brief 012, Milestones 83–87)

Doomscroll Studio is the two-person workspace on top of the existing Doomscroll Together
session. **Doomscroll Together "Lite"** stays the base and the fallback: Host / Join, invitation,
approval, private-network rules, reconnection, shared actions, emergency stop and gaze sharing
from Brief 011. Nothing in it was rebuilt.

## Status

| Component | Status |
|---|---|
| Entry: "Open Doomscroll Studio" in the Together panel once a friend is let in | implemented, automatically verified |
| Workspace layout (you – shared Short – friend; activity bar; diagnostics) | implemented, automatically verified, screenshots (synthetic) |
| One header (Studio title, connection, theme toggle, camera button, Settings, Solo view, Leave); the normal top bar is hidden while Studio is open | implemented, tested |
| The window's own camera view, Short preview and emergency stop move into the workspace (no second camera worker or preview) and back on close | implemented, tested |
| Collapsible participant panels (local only; sharing unchanged) | implemented, tested |
| Mutual webcam sharing (opt-in, three share modes) | implemented; **verified between two processes on one computer**; two computers not tested |
| Remote camera states: not connected, not shared, reconnecting, hidden here, not possible on this network | implemented, tested |
| Activity bar: session time, shared successful actions, you / friend, last action with outcome and who | implemented (Host attribution; recognized gestures are not counted) |
| Diagnostics strip: processing FPS, gaze state, received camera rate and frame age | implemented |
| Integrated Shared Feed | **blocked** (see below); the centre says where the Short comes from |
| Bidirectional Studio gaze | **not implemented**: needs the integrated feed on the guest side (see Multiplayer gaze) |
| Voice / text chat, Dual Feed, Watch Studio | not in this brief; rules prepared (`WATCH_STUDIO_FUTURE.md`) |

## Responsibilities (CP 83.2)

| Concern | Module |
|---|---|
| Session, participants, approval, authentication, control commands, attribution, reconnection | `integrations/coop/session.py` (unchanged protocol; adds `media_credentials()`) |
| Permissions for shared actions | `CoopHost.admission` + the Host's dispatcher (unchanged) |
| Gaze telemetry | `integrations/coop/gaze.py` (unchanged) |
| Webcam media | `integrations/studio/media.py` (packets, peers, server / client), `integrations/studio/session.py` (lifecycle, network rule) |
| Future feeds, queue, Watch gestures | `integrations/studio/permissions.py` (rules only) |
| Workspace UI | `ui/studio_workspace.py` (widgets), `ui/studio_controller.py` (window glue, timer, frames) |

**Failure isolation (CP 83.4).**
- `StudioMedia.reconcile` catches every media error and reports "webcam sharing stopped after an error". It never touches the camera, gestures, local YouTube control, the Co-op session or the emergency stop (tested: `test_a_media_failure_leaves_the_session_alone`).
- Closing the Studio view leaves the session running.

## Shared Feed (M86): blocked

The official pages were read on 2026-11-29 (YouTube Terms of Service, the YouTube API Services developer policies and terms, and the IFrame Player API reference).

| Architecture | Finding | Decision |
|---|---|---|
| B. One player captures the Short and transmits it to the other | YouTube Terms: users may not "access, reproduce, download, distribute, **transmit, broadcast**, display… any Content" except as the service allows; "you may not publicly screen videos"; viewing is for "personal, non-commercial use". The browser's ability to capture a tab is not a permission to retransmit it. | **Not built.** The app does not retransmit YouTube pictures or audio to another person. |
| A. Both clients play the same video through the official embedded player and synchronize video id and play / pause | The Terms allow showing videos "through the embeddable YouTube player". The IFrame API documents `playVideo`, `pauseVideo` and `seekTo`, with a minimum player of 200 × 200 px. **Open points:** (1) the developer policies restrict modifying or blocking any part of a YouTube player, which concerns the gaze heatmap over the video (the exact wording of section III.I was not read in full); (2) Shorts in the embedded player are not addressed; (3) a desktop web view must identify the app correctly; (4) it needs Qt WebEngine (~+150 MB in the package). | **Not built in this run.** Prerequisites: read section III.I verbatim, test Shorts embedding, decide on Qt WebEngine. This is the compliant path to try first. |
| C. Lite fallback: each person uses their own screen-sharing app | Unchanged | **The fallback.** The Studio centre says so to the guest. |

**On the host,** the centre shows the host's own browser live preview (Brief 008, started by the user in the extension). That is the host's own viewing, not a transmission.

## Multiplayer gaze (M87)

- **Lite gaze (guest → host) is preserved.** It is shown in the Studio centre with the friend's marker, individual and combined heatmaps (screenshot 23).
- **A symmetric model (host → guest) is not implemented.** The guest has no integrated view of the Short to draw the host's gaze on (the Shared Feed is blocked). Drawing over another application's screen-share window would mean an overlay on the desktop, which is outside this brief.
- **The message format is ready for it:** positions are tied to a Short context counter, have age limits and a range, and are rate-bounded.
- With the real accuracy measured in GAZE_BENCHMARK_012 (about a quarter of the Short), multiplayer gaze stays labelled **experimental**.

## Media (M85)

Details are in `MEDIA_TRANSPORT.md`.
- Each person chooses: camera picture, background removed, or hand skeleton only.
- The default is off. Joining never sends a picture.
- The friend's camera can be hidden locally without changing their sharing.
- Not shared yet: the clown effect and the eye vectors. They are drawn by the window's camera view, and adding them to the shared picture needs the same compositing on the frame. Planned, not claimed.
