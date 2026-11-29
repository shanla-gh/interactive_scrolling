# Doomscroll Together

Scroll one YouTube Shorts feed with a friend. Both of you swipe with your own webcam; one
browser (the Host's) plays the Shorts. You watch the Host's feed through Discord screen sharing
(or any screen-sharing app you already use). Internally this is "Co-op Lite".

**Status (0.8.0b1):** tested on one computer (loopback, separate processes). Two physical
computers have **not** been tested yet - see the Director procedure at the end.

## What travels between the computers

Only small signed messages: "next Short", "previous Short", "pause/resume", their results, who
did them, and pings. **No** video, camera images, audio, browsing history, URLs or files.
The video reaches your friend only through the screen sharing you start yourself.

## Host (your browser plays the feed)

1. Open YouTube Shorts in your connected browser.
2. In **Your session** (right side of the window; press **«** if it is collapsed to a strip)
   press **Host**. Your name and the port are pre-filled from **Settings -> Doomscroll
   Together**.
3. Choose your name and where your friend joins from:
   * **Local network** - same Wi-Fi or office network.
   * **Private VPN (e.g. Tailscale)** - different places; both computers must be in the same
     private VPN. The app does not install or configure a VPN for you.
   * **All private networks** - listens on every private address of this computer.
4. Press **Copy invitation** and send it to your friend (any messenger). It contains the
   address, the port and a one-time session code. The code expires after 15 minutes if
   nobody joined; **New code** makes a fresh invitation.
5. When your friend connects you see "*Sam* wants to join": press **Let them in** (or
   **Decline**).
6. Start screen sharing of your browser window in Discord.
7. Switch gestures to **Live** (under your camera). Your friend's next / previous / pause
   gestures now control your feed; the panel shows who did the last action.
8. **End session** stops listening at once. **Remove** disconnects your friend. "My friend can
   control the feed" pauses their control without ending the session. The emergency stop
   (**Stop** / Ctrl+Alt+D) still stops all gesture control on your side.

Your friend can never like videos on your account, switch your tabs, control other
applications or read anything from your computer.

## Guest (you watch the Host's feed)

1. Press **Join**, paste the invitation (address, port and code are filled in), choose a name
   different from the Host's and press **Join**.
2. Wait until the Host lets you in ("Playing with *Alex*").
3. Watch the Host's screen share in Discord. Do not open your own YouTube feed - your gestures
   go to the Host's feed.
4. Switch gestures to **Live**. Next, previous and pause go to the Host; likes and tab
   switching are not shared.
5. **Leave** ends your part of the session.

If the connection drops (Wi-Fi hiccup), the app reconnects by itself for up to 30 seconds
without asking the Host again.

## Messages you may see

| Message | What to do |
|---|---|
| The session code is not correct | Paste the invitation again; codes are case-insensitive |
| This invitation has expired | Ask the Host for a new code |
| The host is not available | The Host has no session running, or a firewall on the Host blocks the port |
| The connection timed out | You are not on the same network / not both on the VPN |
| That address cannot be reached from this network | Wrong network or VPN not connected |
| The host only accepts players on a private network or VPN | You connected from a public address; use the same Wi-Fi or a private VPN |
| The host uses a different version | Both update to the same version |
| The session already has a guest | Only two people per session |

## Timing (what the numbers mean)

The diagnostics console (Activity & diagnostics -> Browser and Together) shows:

* **network round trip** - a ping between the two apps;
* **last action confirmed after** - Guest only: from sending a shared action until the Host's
  browser confirmed it (network plus the Host's execution).

Neither includes gesture recognition (measured separately on each computer) nor the delay of
Discord's screen sharing, which the app cannot measure. They are not "gesture-to-video" times.

## Security in short

See `docs/architecture/COOP.md` for details. The session code authenticates both
sides with a challenge-response; every message carries an HMAC and a sequence number, so
forged, modified and replayed messages are rejected. Messages are **not encrypted**: on a
local network others on it could read which actions you take (nothing secret); on a VPN such
as Tailscale the VPN encrypts the traffic. The Host never opens a port to the internet and
refuses public addresses. Windows may ask once whether to allow the app on private networks
when you host; the app never changes firewall rules itself.

## Hiding the panel during a session (Brief 010)

Collapsing **Your session** (») only hides it: the session, your friend's permission and the
live preview keep running. The narrow strip shows a dot (green: connected, amber: waiting for
approval or reconnecting) and the number of people; hover it for the state. **«** brings the
panel back. Focus view hides the panel too, also without ending anything.

## Two-computer check (about 10 minutes, not yet done)

Doomscroll Together has only been tested on one computer (two app instances over loopback). To
validate it on two computers on the same Wi-Fi:

1. Both computers: install the same version, start the app and the camera.
2. Host: **Your session -> Host**, choose *Local network*, **Copy invitation**, send it.
   Windows may ask once to allow the app on private networks; allow it only for private
   networks.
3. Guest: **Join**, paste the invitation, **Join**. Host: **Let them in**. Both panels now
   show both names.
4. Host: switch gestures to **Live** and share the browser window (Discord or similar).
5. Guest: swipe up, down and show the open palm. Check on the Host:
   * each action happens once;
   * the panel names the Guest;
   * a swipe within 1 s of the Host's own swipe is refused (shared cooldown).
6. Guest: try a half-heart and a sideways swipe. Nothing may happen (only next, previous and
   pause are allowed).
7. Host:
   * untick **My friend can control the feed**: the Guest's swipes stop, then tick it again;
   * press **Stop gesture control**: the Guest's swipes stop too.
8. Collapse **Your session** on both computers, swipe again, expand: the session is still
   running.
9. Guest: switch Wi-Fi off for 10 s and on again: the panel shows *Reconnecting...* and
   resumes within 30 s.
10. Host: **End session**: the Guest sees that the host ended it and is not reconnected.

Note the round trip and confirmation times shown in **Diagnostics -> Browser and Together**
on the Guest.

## Sharing where you look (Brief 011, optional)

If both of you have a gaze calibration (Settings -> Eye tracking -> Calibrate), the Host's
app can show where each of you looks on the Short: your marker (green ring, *You*) and your
friend's (blue square with their name), and individual or combined heatmaps. The Guest sees
them in the Host's shared window.

**It is off by default and needs both of you:** each switches on Settings -> Eye tracking ->
Doomscroll Together -> *Share my estimated gaze position with my friend*. Either of you can
switch it off at any time; the friend's marker and heatmap disappear at once. Turning on eye
tracking alone shares nothing.

**Only over an encrypted private network.** The Doomscroll Together connection is signed but
not encrypted, so gaze sharing works only when the Guest is connected through an encrypted
private network such as Tailscale (addresses 100.64.x.x), or on the same computer. On an
ordinary Wi-Fi the setting stays inactive and says "Sharing not possible: ...". The app never
installs or configures a VPN.

**Guest: tell your app where the shared Short is.** Your app does not see the Host's feed; it
sees your screen. Open the Host's screen share, then Settings -> Eye tracking -> *Set where the
shared Short is on my screen...*, drag a rectangle around the Short in the screen-sharing
window and press Enter. Do it again if you move or resize that window.

**What is sent:** one position on the Short (two numbers), whether it is inside the Short, and
a counter that changes with each new Short; at most 10 times a second, Guest -> Host. Never
camera images, eye data, head angles, calibration data or anything else from your screen.
Details: `docs/architecture/COOP_GAZE_PROTOCOL.md`.

**Heatmap views** (Host, Settings -> Eye tracking -> Heatmap): *Mine*, *My friend's*,
*Combined (each of us counts equally)*: each person's map is scaled to their own viewing time
before averaging, so the person observed longer does not dominate.

**Limits:** both points are webcam estimates (accuracy not yet measured on people). The
friend's point arrives later than yours: their camera, the network and the screen-sharing
delay add up to roughly 0.3-1.5 s, so it is approximate in time as well. Right after a new
Short, the friend's positions are ignored for 1.5 s.

### Two-computer gaze check (not yet done)

After the two-computer check above, with both computers on Tailscale (or a similar private
VPN) and both calibrated:

1. Host: Host, *Friend joins from* -> the VPN entry (100.64.x.x address); Guest joins with
   that invitation; Host lets them in.
2. Guest: set where the shared Short is on your screen (rectangle around the Short in the
   screen-sharing window).
3. Both: switch on *Share my estimated gaze position*. The Host's Settings say "Sharing: on
   with <name> (encrypted private network)".
4. Host: *Show* -> *Gaze point*. Guest: look at the top, then the bottom of the Short; the
   blue marker on the Host should follow (with a delay).
5. Host: *Heatmap* -> *Combined*; then the Host swipes to the next Short: both heatmaps start
   again.
6. Guest: switch sharing off: the blue marker disappears on the Host at once.
7. Repeat step 3 on an ordinary Wi-Fi connection: sharing must say it is not possible.
