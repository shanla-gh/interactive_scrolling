# Voice chat — architecture (Brief 014, M113)

**Status: deferred. Nothing implemented.** Brief 014 allows voice only "if sufficient motion,
playback and security progress has been established". The Motion Engine targets are not met
(the P0 priority), the Shared Feed is a development feature pending an application identity,
and no two-computer test has been possible. Voice would also be the first feature to capture a
microphone, so it should not be built before it can be verified on two physical computers.

## Proposed design

| Concern | Choice | Reason |
|---|---|---|
| Transport | **WebRTC** (DTLS-SRTP, ICE) via `aiortc` in its own process, or WebRTC inside the WebView2 player process (the browser's own audio stack) | established, encrypted, jitter buffer and packet-loss concealment built in; no custom media protocol |
| Codec | **Opus** (WebRTC default) | low latency, robust to loss |
| Echo cancellation / noise suppression | the WebRTC audio processing (in WebView2: built in) | YouTube audio from speakers would otherwise loop back to the friend |
| Signalling | the existing encrypted Co-op session (TLS 1.3, protocol 2): offer / answer / ICE messages, signed | no server; private networks only (as now) |
| Separate audio paths | YouTube (each player's own output), friend's voice (WebRTC output), local microphone (WebRTC input only), future effects (local only) | the microphone track never carries YouTube or system audio; no system-audio capture |
| Controls | microphone and speaker selection, microphone mute, friend mute, input level, output volume, connection state; push-to-talk optional | Brief 014 CP 113.2 |
| Consent | the microphone opens only after the user's explicit switch, never on joining; switching off (or the friend leaving) stops capture at once | Brief 014 CP 113.2 |

**WebView2 option.** The player process already hosts Chromium, whose WebRTC stack includes
echo cancellation and device selection. Voice inside that process would add no packages.
It needs: a page-level microphone permission handled by the app (no prompt surprises),
signalling through the app's encrypted session, and a check that the microphone is released
when the window is closed. This is the preferred direction to evaluate first.

**aiortc option.** Pure Python plus PyAV/FFmpeg (about +60 MB, LGPL components). Device
capture would need a separate audio library, and echo cancellation is not included.

## Validation plan (when authorized)

Two physical computers on a home network and over a private VPN: mouth-to-ear latency (clap
test), dropouts per minute, CPU, bandwidth, device switching, mute and consent-revocation
timing, recovery after a network drop, and echo with speakers. Synthetic two-process tests
can verify mute, consent and lifecycle, but not conversational quality.
