# Voice for Doomscroll Together: Brief 015 (M121)

Status: **implemented as a development feature, verified on one computer with synthetic
audio.** It has not been used by two people on two computers. No claim is made about:

* conversational quality;
* echo cancellation with real speakers;
* behaviour over the internet.

The Brief 014 design (`VOICE_ARCHITECTURE.md`) proposed WebRTC inside WebView2 as the first
option. Brief 015 measured that option and built it.

## 1. Architecture

```
 App process (Qt)                                  Friend's app
 ┌──────────────────────────┐   encrypted session   ┌──────────────────────────┐
 │ VoicePanel (controls)    │   (TLS 1.3, signed    │                          │
 │ VoiceController ─ VoiceLink ── voice parts) ───── │ VoiceLink ─ VoiceController│
 │   │ loopback + token     │                       │   │                      │
 └───┼──────────────────────┘                       └───┼──────────────────────┘
     ▼                                                   ▼
 Voice process (--voice-host): WebView2         Voice process (WebView2)
   voice page: RTCPeerConnection ◄── DTLS-SRTP audio (Opus) ──► RTCPeerConnection
   permission gate (app decides)                 private network, host candidates only
```

| Concern | Decision | Why (measured where possible) |
|---|---|---|
| Media stack | the browser's WebRTC inside WebView2, in its own process (`voice/process.py`) | jitter buffer, loss concealment, Opus and audio processing are built in; no new Python packages; the voice process cannot freeze the UI or the camera pipeline, and a crash there leaves the app running |
| Encryption | WebRTC's DTLS-SRTP: **DTLS 1.3 negotiated** (`tlsVersion FEFC`), TLS_AES_128_GCM_SHA256 for the handshake, SRTP_AES128_CM_HMAC_SHA1_80 for media | no custom cryptography (the brief's rule) |
| Signalling | the existing encrypted session (TLS 1.3, HMAC-signed, sequence-numbered): a new `voice` message type | no server; the session already authenticates both people |
| Message size | SDP split into parts of at most 1200 characters (`voice/link.py`); every part is a normal signed message under the unchanged 2 KB limit; reassembly is capped at 16 parts and 4 incomplete messages | the 2 KB limit is a security property of the session protocol and stays |
| Network path | `iceServers: []`: host candidates only (LAN or private VPN), with real host addresses instead of mDNS names (`--disable-features=WebRtcHideLocalIpsWithMdns`), so a VPN path works even before a microphone is on | nothing contacts a third party; consistent with the session (private networks only). Internet use needs STUN / TURN: see `MULTIPLAYER_CONNECTIVITY_015.md` |
| Audio paths | only the microphone track is sent; the friend's voice plays in its own element in the voice process; YouTube plays in the browser or player | Windows shows voice and YouTube as separate audio sessions (separate volumes); no system or YouTube audio is captured |
| Echo / noise | `echoCancellation`, `noiseSuppression`, `autoGainControl` requested; `getSettings()` confirms they are applied | effectiveness with real speakers is **not measured** |

### Consent and lifecycle

1. **Joining a session does nothing.** The voice controls appear only once the friend is
   approved.
2. **Voice: on** starts the voice process and sends `ready`. When both people are ready, the
   Host's page offers and the Guest's page answers. The call is then **receive-only**: the
   audio sender has no track.
3. **Microphone: on** asks once per session ("Sam will hear you until..."). Then:
   * the app's **permission gate** allows WebView2's microphone request (only now);
   * the track is attached with `replaceTrack`, with no renegotiation.

   WebView2's own prompt never appears, and the decision is never saved in the browser
   profile.
4. **Capture stops immediately** in each of these cases:
   * the microphone switch is turned off (track `ended` in 0.4 ms, silence at the friend
     in 0.36 s);
   * either person turns voice off (the other side's microphone is stopped too; tested);
   * the session ends (the controller detaches and the voice process quits);
   * the app closes;
   * the voice process loses the app's connection (it leaves and quits by itself).
5. Mute keeps the device open but sends silence. Push-to-talk is implemented in the page, but
   has no UI control yet (it needs a hold-to-talk key; global hotkeys give no key-up event).

Nothing is recorded or stored. Device ids are per session (WebView2 runs in private mode), so
the chosen microphone and speaker are not remembered between sessions.

### Attack surface

* A guest can send voice messages only after approval. Unknown kinds, malformed parts and
  invalid reassembled signalling are refused before anything reaches the page. More than
  40 voice messages per second is a protocol error, and repeated errors close the
  connection (as for every message).
* Signalling content reaches the page only as a validated object:
  * `offer` and `answer` carry an SDP string;
  * `ice` carries a candidate object;
  * `bye` carries nothing.

  No script or HTML from the network is evaluated.
* The voice process accepts commands only from the app, over loopback with a one-time token.

## 2. Measurements (synthetic, one computer)

`scripts/voice_probe_015.py` runs two voice pages with Chromium's fake microphone fed by a
generated 440 Hz tone, so no real microphone is opened. Results from 30 November 2026,
`reports/b15/voice_probe.json`:

| Measure | Result |
|---|---|
| microphone requested without consent | denied (`NotAllowedError`), recorded by the gate |
| page ready | 1.4 s |
| connection set-up (offer → connected, loopback) | 0.25 s |
| switch on → tone at the friend | 0.80 s (permission, capture start, first packets, meter) |
| mute → silence at the friend | 0.13 s |
| unmute → audio | 0.11 s |
| push-to-talk idle → silence / talk → audio | 0.16 s / 0.09 s |
| revocation → track ended / silence at the friend | 0.4 ms / 0.36 s |
| re-enable after revocation | denied |
| friend leaves → this side closed | 2 ms |
| packets and bitrate | 50.7 per second (20 ms Opus frames), 0 lost, 0 concealed samples; 44.8 kbit/s per direction including RTP headers |
| jitter-buffer delay (receiver) | 30 ms |
| round-trip time | 0–1 ms (loopback) |
| CPU, all WebView2 processes of both peers | 13.9 % of one core = 0.7 % of the machine |
| memory, both peers | 630 MB (8 WebView2 processes; one peer is about half) |
| microphone and speaker selection | the requested fake device is the one captured; the speaker can be set |

The times to silence include the friend's 50 ms meter interval and the jitter buffer. They
are upper bounds for the stack, not the network.

**What these numbers do not show:**

* mouth-to-ear latency (needs two computers and an acoustic test, such as a clap recorded
  on both sides);
* echo with loudspeakers;
* behaviour under packet loss;
* Wi-Fi;
* firewall prompts (Windows Defender may ask about `msedgewebview2.exe` on first use;
  untested);
* CPU on a slower computer.

## 3. Tests

| Test | Covers |
|---|---|
| `tests/unit/test_voice.py` | signalling validation; refusal of oversized or unknown messages; who offers; splitting and reassembly within the 2 KB limit; bounded incomplete messages |
| `tests/integration/test_coop_voice.py` | voice messages refused before approval; both directions over a real TLS session; malformed messages and flooding refused |
| `tests/integration/test_voice_webview2.py` | the probe's safety properties: no capture on joining, denial without consent, DTLS-SRTP, Opus, mute, push-to-talk, revocation, device selection |
| `tests/integration/test_voice_e2e.py` | two `VoiceController`s with real voice processes over a real session: nothing until both turn voice on; connected without microphones; the Host's tone reaches the Guest; the Guest turning voice off stops the Host's microphone; the session ending removes voice |

## 4. Not done in Brief 015

| Item | Reason |
|---|---|
| Two-computer validation | there is one computer; the protocol is in `MULTIPLAYER_CONNECTIVITY_015.md` §5 |
| Ducking (lowering YouTube while the friend speaks) | optional in the brief. The speaking signal exists, but lowering YouTube needs the player or browser volume path and real listening tests |
| Push-to-talk control | needs a hold-to-talk key design (global hotkeys report no key release) |
| Remembered devices | WebView2 private mode gives per-session device ids; matching by label is possible later |
| Internet calls | no STUN / TURN by design; see the connectivity document |

## 5. Brief 015.2 (M140): voice evolution

| Addition | Behaviour | Verification |
|---|---|---|
| **Input meter** | The voice panel shows your microphone's level while it is on. | `test_voice_e2e.py` (the local level rises with the generated tone) |
| **Push-to-talk** | A switch in the voice panel, then a **Hold to talk** button: silence until the button is held. The setting is applied again when voice restarts. | `test_voice_e2e.py`: between two controllers over a real session, the friend hears nothing until the button is held |
| **Microphone removed mid-call** | The track's `ended` event stops capture at once: the sender is set to nothing, the app reports "device removed", and nothing resumes by itself. | `voice_probe_015.py` (device-removed step: the friend hears silence), `test_voice_webview2.py` |
| **Lost connection** | A **Reconnect** button appears. It rejoins the call; the microphone is not switched back on by itself. | `test_voice_e2e.py` |
| **Mute in the strip** (UI 2.0) | While your microphone is on, Mute / Unmute is also available under the Short. Switching the microphone **on** stays in the Together panel, with its confirmation. | `test_accessibility.py`, `main_window._follow_mic_button` |
| **Effect sounds stay out of the call** | Custom effect sounds play locally through their own audio output. They are never added to the voice track, and YouTube audio is never routed into it. | by construction: the voice page's only track is `getUserMedia`'s microphone |

**Echo, noise and gain.** The browser's own processing (`echoCancellation`,
`noiseSuppression`, `autoGainControl`) is requested, and the browser confirms it is applied.
This is Chromium's acoustic echo cancellation, not amplitude gating. Its effect cannot be shown
on one computer with generated audio: there is no path from a speaker back into a
microphone. Conversational quality, latency with people and echo in a real room therefore
remain **unvalidated**, and need the two-computer protocol.

**Consent (unchanged).** Joining a room never opens the microphone. Each person turns voice
on, then the microphone on, with a confirmation. Capture stops on mute-off, on revocation,
when the device disappears and when the session ends. Nothing is recorded.

**Combined cost** (`benchmark_combined_0152.py`, physical webcam, 20 s per phase): with two
voice peers running next to the app, Diagnostics open and an effect twice a second, the app
processed 30.8 frames per second with a median capture-to-result latency of 12.8 ms. There
were no dropped frames and no UI stalls. The baseline was 30.7 fps and 12.7 ms.

**Still not done:**

* ducking;
* remembered devices;
* internet calls (no STUN / TURN, by design);
* a two-computer validation.
