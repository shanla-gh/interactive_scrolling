# Media transport for Doomscroll Studio (Brief 012, CP 83.3 and M85)

## Choice

| Option | Bidirectional video | Encryption | Latency / buffering | Windows + Python / Qt | Package cost | Licence | LAN / VPN without servers | Verdict |
|---|---|---|---|---|---|---|---|---|
| WebRTC (aiortc + PyAV) | yes | DTLS-SRTP | low, congestion control | works, asyncio next to Qt threads | about +60 MB (FFmpeg build), native wheels | BSD / LGPL (FFmpeg) | yes, but ICE / signalling plumbing | **later**: when audio, encryption on a LAN or internet use are needed |
| Qt Multimedia | capture and playback only | – | – | yes | in PySide6 | LGPL | no network transport | no |
| GStreamer (WebRTC or RTP) | yes | SRTP possible | low | heavy runtime on Windows | +100 MB+ | LGPL | yes | no |
| **JPEG over a second authenticated WebSocket** (chosen) | yes | none in the app: **VPN or loopback only** | latest frame only, bounded | the existing `websockets` and OpenCV | **0 MB** | existing | yes, the existing network rules | **first implementation** |

The chosen option reuses the session code, private-network checks, port selection and
dependencies that Doomscroll Together already ships, and needs no relay or public server.

## Protocol

- **Endpoint.** The Host listens on its session port + 1, only while an approved Guest is connected, and only for that Guest's address. The Guest connects to `ws://host:port+1/media`.
- **Key.** `HMAC-SHA256(Co-op session key, "media-v1")`. The session key is the one the Co-op handshake derived; neither the code nor a key travels.
- **Handshake.** The Guest sends a nonce and an HMAC of it. The Host sends its own nonce and an HMAC over both nonces. Either side closes on a mismatch.
- **Packets (binary).** `ISM1` | kind (1 frame, 2 state) | sequence (8 bytes) | sender time (ms) | HMAC-SHA256 over header and payload | payload. Sequence numbers increase strictly, so replays and reordering are dropped.
- **Frames.** JPEG only (quality 60, 320 px wide, aspect kept), at most 60 KB and 640 px in each dimension, decoded with OpenCV. At most 10 per second.
- **State.** `{"sharing": bool, "mode": ...}`. Sharing off clears the receiver's picture immediately; a frame arriving while the sender says "not sharing" is rejected.
- **Bounds.**
  - The sender keeps one unsent frame; a newer frame replaces it, which is counted.
  - The receiver keeps only the newest decoded frame.
  - 20 invalid packets close the connection.
- **Network rule.** VPN range (100.64.0.0/10) or loopback. A plain local network is refused with an explanation, the same rule as gaze sharing.

## Measurements

Two processes on one computer, loopback, synthetic 640 × 360 pictures, 20 s, `scripts/benchmark_studio_media.py`. Results are in `reports/b12/studio_media.json`.

| Measure | Host → Guest | Guest → Host |
|---|---|---|
| Delivered frames per second (10 / s limit, 30 / s camera loop) | 8.6 | 8.6 |
| Frames sent / received / rejected | 170 / 170 / 0 | 171 / 171 / 0 |
| Encode (resize + JPEG), median | 0.33 ms | 0.36 ms |
| Decode, median | 0.22 ms | 0.22 ms |
| Frame age at the receiver, median / p95 (same clock) | 0.8 / 2.1 ms | 0.85 / 2.1 ms |
| Bandwidth | 167 kbit/s | 168 kbit/s |
| CPU per process (share of all cores) | 0.17 % | 0.17 % |
| Sharing switched off → picture gone at the friend | 1.6 ms | – |

**Real camera pictures are larger than the synthetic ones:**
- textured picture: about 5 KB per frame, about 0.4 Mbit/s;
- worst case (noise): 17.5 KB, about 1.4 Mbit/s at 10 frames per second.

**Not measured:**
- a real VPN between two computers;
- packet loss;
- Wi-Fi jitter.

**Hand-tracking impact:**
- Encoding happens on the UI thread at most 10 times per second, from the frame the window already shows. The tracking pipeline is not involved, and no camera is opened twice.
- See PERFORMANCE_012 for the motion engine.

## Brief 013 changes (0.13.0b1)

* **Encryption:** the media WebSocket runs over **TLS 1.3** (`wss://`), with a per-connection
  self-signed certificate whose fingerprint is bound into the HMAC handshake. With TLS, a
  private local network is allowed for webcam media. Without the `cryptography` package the
  rule above still applies. Details and threats: `MEDIA_SECURITY.md`.
* **Frame rate:** target 24 per second with a rate credit (a 30 fps camera gives 24, not
  every other frame). The sender adapts down to 8 per second when frames are still unsent when
  the next is ready, and climbs back by 0.25 per sent frame. The friend's picture is redrawn on
  its own 30 ms timer; the 100 ms Studio tick had capped the display at 10 per second.
  Background-removed sharing is limited by the 15 fps segmenter (frames without a fresh mask
  are not sent).

Two processes, loopback, synthetic 640 × 360, 20 s, three runs (`reports/b13/media_tls_run*.json`):

| Measure | Brief 012 | Brief 013 (TLS 1.3) |
|---|---|---|
| Delivered frames per second, each way | 8.6 | 23.75–24.2 |
| Frames rejected | 0 | 0 |
| Unsent frames replaced | — | 0 |
| Encode median / decode median | 0.33 / 0.22 ms | 0.68–0.79 / 0.38–0.42 ms |
| Frame age at the receiver, median / p95 | 0.8 / 2.1 ms | 1.76–1.97 / 2.9–3.4 ms |
| Bandwidth Host → Guest | 167 kbit/s | 470 kbit/s |
| CPU per process (share of the machine) | — | 0.40–0.45 % |
| Sharing off until the picture is cleared | — | 5.6–71.8 ms |
| Cipher | none | `TLSv1.3 TLS_AES_256_GCM_SHA384` (recorded in run 3; runs 1–2 predate the field) |

One computer only. Not a two-computer or VPN measurement.
