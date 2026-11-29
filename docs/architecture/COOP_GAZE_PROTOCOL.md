# Doomscroll Together gaze sharing protocol (Brief 011)

Code: `integrations/coop/gaze.py` (rules, validation), `integrations/coop/session.py` (host and
guest handlers), `services.py` (consent and context wiring), `ui/gaze_controller.py`
(display). Tests: `tests/integration/test_coop_gaze.py` (16).

## Model

Doomscroll Together has one host and one guest. The host's browser plays the Short; the guest
watches it through screen sharing (for example Discord) of the host's app window. Gaze
therefore travels **guest -> host only**: the host's app draws both gaze points and heatmaps
over the Short, and the guest sees them in the shared picture. The host's own gaze never
leaves the host's computer.

The guest's own app needs to know where the shared Short appears on the guest's screen:
**Settings -> Eye tracking -> Set where the shared Short is on my screen...** (a translucent
overlay; drag a rectangle around the Short in the screen-sharing window, Enter confirms). The
guest's calibrated gaze is mapped into that rectangle to give `u, v` on the Short.

## What travels

Only inside the existing authenticated Doomscroll Together session (HMAC-signed messages with
sequence numbers, 2 KB limit, strict schema; `docs/architecture/COOP.md`):

| Message | Direction | Fields | Meaning |
|---|---|---|---|
| `gaze_consent` | guest -> host | `share`: bool | the guest's own "share my gaze" setting; sent on approval and on every change. Also tells the host the guest understands gaze messages. |
| `gaze_state` | host -> guest | `share`: bool, `secure`: bool, `ctx`: int | the host's own consent, whether the connection is encrypted, the current Short counter. Sent only to a guest that sent `gaze_consent` (older guests never see it). |
| `gaze` | guest -> host | `ctx`: int, `u`, `v`: number or null, `inside`: bool, `ms` (session clock) | one position on the Short, 3 decimals, or none |

Never sent: camera images, face images, landmarks or meshes, iris positions, head angles or
their history, calibration data, screen contents, the Short's identity (only a counter that
changes when the host's Short changes).

## Rules (enforced by the host; the guest also sends only when they hold)

1. **Both agreed:** the host's and the guest's own *Share my estimated gaze position* settings
   (both off by default). Eye tracking itself never shares anything.
2. **Encrypted transport:** the session is authenticated but not encrypted. Sharing is allowed
   only when the guest's address is on an encrypted private network (100.64.0.0/10, the range
   Tailscale and similar WireGuard VPNs use) or on this computer. On an ordinary Wi-Fi or LAN,
   sharing stays off and both sides say why. No VPN is installed or configured by the app.
3. **Approved guest** only.
4. **Rate:** the guest sends at most 10 positions per second (only the newest); the host
   accepts at most 20 per second and drops the rest ("rate limit").
5. **Fresh:** positions older than 1 s (clock offset corrected) are dropped ("too old").
6. **Same Short:** a position must carry the host's current counter; after a Short change the
   host ignores positions for 1.5 s, because the guest sees the new Short later through
   screen sharing ("another Short").
7. **Valid:** finite numbers in -0.5..1.5, `inside` consistent with the position, `u`/`v`
   both null or both numbers. Anything else is a protocol error (five close the connection).
8. **Display only:** an accepted position goes to `GazeController.remote` and is drawn. It
   never reaches the action dispatcher, gesture engine or browser.
9. **Ending:** switching sharing off on either side, removing the guest, the guest leaving or
   the session ending removes the friend's marker and heatmap at once.

The host counts dropped positions by reason (Settings -> Diagnostics -> Eye tracking).

## Timing

The remote marker is drawn when a position arrives and hidden after 1 s without one (never
extrapolated). End-to-end delay = guest camera and estimate (~0.1-0.3 s) + network + the
screen-sharing delay of the guest's picture (unknown, often 0.2-1 s). The friend's point is
therefore approximate in time as well as in space; frame-accurate synchronization is not
claimed.

Measured on one computer (loopback, `scripts/gaze_endurance.py`, 20 min): 9,148 positions
accepted, 353 dropped as "another Short" (the 1.5 s grace after each of 29 Short changes),
none dropped for rate, age or validity. Two computers over a real VPN are not yet tested.
