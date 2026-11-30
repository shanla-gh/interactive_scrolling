# Multiplayer security, connectivity and reliability: Brief 015 (M122)

Status: **security preserved and extended to voice; connectivity researched; two-computer
protocol prepared.** No second computer was available, and none is simulated or claimed.
No router, firewall, account or server was changed or created.

## 1. Security: what holds, and what Brief 015 added

| Property | Since | Brief 015 |
|---|---|---|
| The session runs over TLS 1.3; both authentication MACs bind the certificate fingerprint | Brief 014 (protocol 2) | unchanged; all co-op tests pass |
| Mutual challenge-response from the 80-bit session code (the code never travels) | Brief 008 | unchanged |
| Every message is HMAC-signed with a strictly increasing sequence number (forgery and replay rejected) | Brief 008 | voice messages use the same envelope |
| 2 KB message limit, strict schema, fixed message types | Brief 008 | **kept**: voice signalling is split into parts under the limit, not exempted from it |
| Host approval before anything is accepted from a Guest | Brief 008 | voice is refused before approval (tested) |
| Peers from public addresses refused (private ranges, link-local, loopback and the VPN range 100.64.0.0/10 accepted) | Brief 008 / 010 | unchanged; voice also uses host candidates only |
| Flood protection | actions: shared cooldown | voice: 40 messages per second, then protocol errors close the connection |
| Media encryption | (no media before) | voice: WebRTC DTLS-SRTP, DTLS 1.3 negotiated (measured) |
| Invalid messages | repeated errors close the connection | applies to voice |

Voice exposes the computer's private IP address to the friend in its ICE candidates. Real
addresses are used instead of mDNS names, so that VPN paths work (`voice/process.py`). The
candidates travel only inside the authenticated, encrypted session to the approved friend,
who already knows the address the session runs on. The voice probe stores only the
candidate type and the address class, never the address.

## 2. Reliability

Behaviour on this computer, in tests:

* **Guest reconnect (Brief 014).** After an interrupted connection, the Guest resumes with
  its approval if the Host still runs the session. The voice controller keeps its state
  while the session's role and peer stay the same; the direct WebRTC audio path does not
  depend on the session connection and continues if the network allows. If the session
  ends, voice ends on both sides: the processes quit and the microphones are released
  (`test_voice_e2e`).
* **Stale state.** Voice state is per session and per friend. A new session or another
  friend starts from "off". A withdrawn microphone switch is never restored after a
  reconnect. The same rule holds for gaze consent.
* **Unbounded resources.** Voice reassembly holds at most 4 incomplete messages of at most
  16 parts. The voice process exits when the app's connection closes, and the voice
  controller shuts it down when the app closes.

## 3. Getting two computers connected

The session needs the Guest to reach the Host's TCP port (47816 by default). Voice needs
UDP between the two voice processes. Options, from least to most infrastructure:

| Path | Session | Voice | Cost | Status |
|---|---|---|---|---|
| **Same home network** (Wi-Fi or cable) | works (private addresses) | host candidates work | none | supported; the primary case |
| **Private VPN** (Tailscale, ZeroTier or similar; both people install it) | works: the 100.64.0.0/10 range is accepted | works with real host addresses (mDNS hiding disabled for voice) | Tailscale's personal plan is free for non-commercial use, up to six users, unlimited personal devices (April 2026 pricing; third-party summaries, check before relying on it) | **recommended for friends on different networks**; nothing to change in the app or the router. WireGuard encryption sits under the session's own TLS |
| Port forwarding on the Host's router | would expose the session port to the internet | voice would also need STUN | none | **not supported**: the app refuses public peers by design, and the brief forbids exposing an unauthenticated service. The session is authenticated, but its threat model assumes a private network |
| STUN (public address discovery) | does not help the TCP session | helps UDP through many home NATs, not symmetric NATs | free (Cloudflare STUN: free and unlimited) | possible later; only meaningful with a public session path |
| TURN relay | does not carry the session | relays voice when nothing else works | Cloudflare Realtime TURN: $0.05 per GB egress, first 1,000 GB per month free; Metered: $99/month for 150 GB; Twilio about $0.40/GB (secondary source) | needs an account, an API key and a small credential service (short-lived TURN credentials must not be shipped in the app). **Needs the Director's authorisation**, so not done |

**What voice costs over a relay.** Measured: 44.8 kbit/s per direction including RTP headers,
about 56 kbit/s with UDP/IP. A relayed call sends both directions through the relay:

* about 50 MB per hour of call;
* about $0.0025 per hour at $0.05/GB;
* inside Cloudflare's free allowance up to about 20,000 call-hours a month.

The cost is not the obstacle. The obstacle is operating an account and a credential
service, which is the authorisation question.

**Recommendation.** Keep the private-network design. For friends on different networks,
document the VPN route (Tailscale) in the Doomscroll Together guide. Revisit STUN and TURN
only together with a decision about an internet-facing session, which is a security design
of its own (rendezvous, identity, abuse) and not a configuration change.

## 4. Firewall

Windows Defender Firewall may ask, on first use, whether the app or `msedgewebview2.exe` may
accept connections on private networks. The app never changes firewall rules. The Host's
session already needs the app allowed on private networks (Brief 008 guide). Whether voice
triggers a second prompt for `msedgewebview2.exe` is **untested**: it needs a second
computer.

## 5. Two-computer test protocol (for the Director, when a second computer is available)

Two Windows computers, A (Host) and B (Guest), each with the app (the same version) and the
browser extension paired on A. Both start on the same home network; part 4 repeats with
Tailscale. Use headphones on at least one side until the echo test. Record the results in
`docs/validation/TWO_COMPUTER_016.md`.

**Part 1. Session.**

1. A: Doomscroll Together > Host. Send the invitation to B.
2. B: Join, then A: Let them in. Note the time from Join to Approved.
3. B swipes up five times. On A, the Short changes each time. Note B's "confirmed in" times
   (session panel).
4. A ends the session. B shows "ended". B joins again with the same invitation: refused
   (expired).

**Part 2. Shared Feed.**

1. A: tick "Let my friend play the same Short". B: Watch the same Short here.
2. Play, pause, and swipe. Note how far B's position is behind A's (the player shows it).

**Part 3. Voice, same network.**

1. B turns voice on: no call yet ("Waiting for ..."). A turns voice on: both show "Voice
   connected", with both microphones off.
2. A: Microphone on (confirm). B hears A. B: Microphone on. Talk for two minutes.
3. **Mouth-to-ear latency.** Put both computers side by side, each person with headphones.
   Hold a phone recording video between them, A's microphone near the phone. Clap at A: the
   clap reaches the phone directly and again through B's headphones (held to the phone).
   The time between the two claps in the video is the one-way latency. Repeat 5 times.
4. **Echo.** Move B to another room and unplug B's headphones (loudspeakers). A talks for
   one minute. Does A hear themself back? Rate it: none / faint / disturbing.
5. Mute, Mute friend, the volume slider, and Devices (choose another microphone if there is
   one): each behaves as labelled.
6. **Consent.** A turns the microphone off. Windows' microphone indicator (taskbar) must
   disappear on A within a second. B turns voice off: A's microphone indicator disappears
   too.
7. **Network drop.** B disconnects Wi-Fi for 10 s, then reconnects. Note:
   * whether the session resumes;
   * whether voice resumes, or must be turned on again;
   * any error text.
8. CPU: Task Manager on both, during a call with YouTube playing.
9. Firewall: note every prompt, with its exact text.

**Part 4. Different networks.** Repeat Part 1 and Part 3 steps 1–2 and 7 over Tailscale,
with B on a phone hotspot.

**Pass criteria (proposed).**

* Join to approved under 5 s.
* Shared actions confirmed under 300 ms on LAN.
* Mouth-to-ear latency under 250 ms on LAN.
* No disturbing echo with loudspeakers.
* The microphone indicator always off within 1 s of the switch.
* No crash or hang in any step.
