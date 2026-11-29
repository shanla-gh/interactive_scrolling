# Media security — Brief 013, M98

What protects each kind of data that leaves the computer in a Doomscroll Together session.

## 1. Summary

| Channel | Carries | Authenticated | Encrypted | Allowed networks |
|---|---|---|---|---|
| Co-op session (WebSocket, session port) | names, gesture requests and results, shared-control state, gaze positions (with consent), Shared Feed state (with consent) | yes: HMAC-SHA256 per message, session key | **no** | private networks only (local, VPN, this computer); public addresses refused |
| Gaze positions (inside the session) | relative point inside the Short | yes | no, so only over an encrypted VPN or on one computer (Brief 011 rule, unchanged) | VPN, loopback |
| Shared Feed (inside the session) | video id, paused, position | yes | no | the session's networks; the id is the public video id |
| **Studio webcam media** (port + 1) | camera picture, background-removed picture or hand skeleton | yes: HMAC per packet plus a key-bound handshake | **yes: TLS 1.3** (Brief 013) | **with TLS:** local, VPN, loopback. **Without the library:** VPN, loopback (fail closed) |

"A signed message is not equivalent to an encrypted message" (Brief 013). This is why the
session itself is still listed as unencrypted, and why gaze keeps its VPN-only rule.

## 2. Webcam media: TLS 1.3 bound to the session key

* **Cipher:** standard TLS 1.3 from Python's `ssl` module (OpenSSL), minimum version TLS 1.3 on
  both sides. Measured: `TLSv1.3 TLS_AES_256_GCM_SHA384` on both sides.
* **Certificate:** for each media connection the Host creates a fresh self-signed certificate
  (ECDSA P-256, valid one day) with `cryptography`. The private key is in memory, except for
  the moment `ssl` loads it from a private temporary file, which is deleted immediately.
* **Why the Guest can trust it without a certificate authority (channel binding):** the
  Guest reads the SHA-256 fingerprint of the certificate the connection presented and includes
  it in its HMAC hello. The key is `HMAC(session key, "media-v1")`, and the session key comes
  from the 80-bit invitation code and both nonces. The Host only answers a hello that names
  *its own* certificate, and its answer covers the fingerprint too. A relay in the middle must
  present a different certificate, so the Host rejects its hello even though it can forward the
  messages. This is the "tls-server-end-point" binding of RFC 5929, with the session key in the
  role of the certificate authority. There is no custom cipher, key exchange or record format.
* **Inside TLS, unchanged:** a per-packet HMAC and strictly increasing sequence numbers (replay
  protection), size limits, JPEG-only decoding, 20 invalid packets close the connection, and
  only the approved Guest's address is accepted.
* **Fail closed:** without `cryptography` the media endpoint does not offer TLS, and a plain
  local network is refused with "Webcam sharing over a local network needs encryption…". If
  background removal has no mask for a frame, that frame is not sent (Brief 012 rule,
  unchanged).

Tests (`tests/integration/test_studio_media.py`): round trip over TLS with TLS 1.3 confirmed;
**a relay presenting another certificate is refused** even with the right session key; a
plain client cannot talk to a TLS server; the LAN rule with and without TLS.

## 3. Threats not covered

* **The Co-op session channel is not encrypted.** A network observer on the same private
  network can read names, gesture requests, and the Shared Feed video id. Gaze positions are
  only sent over an encrypted VPN or on one computer. Moving the session to TLS with the same
  binding is the natural next step. It was not done in this brief, to keep 0.12 compatibility
  for the session.
* A leaked invitation code before the session starts allows impersonation (unchanged; codes
  expire and need approval).
* Endpoint security (malware on either computer) is out of scope.
* No internet use: public addresses are refused. No relay or STUN/TURN server exists. Internet
  sessions need a VPN such as Tailscale. "Do not claim unrestricted internet connectivity
  based on local or VPN testing."

## 4. Verification status

* One computer, loopback, two processes: verified (TLS cipher, 24 fps, relay refusal).
* **Two physical computers: not verified** (not authorised in this brief).
* No external security review.

## 5. Dependency

`cryptography` 50.0.2: Apache-2.0 OR BSD-3-Clause (wheel metadata), 3.8 MB Windows wheel,
bundles OpenSSL. Its dependencies cffi 2.1.1 (MIT-0) and pycparser 3.12 (BSD-3-Clause) were
already installed. Listed in `docs/THIRD_PARTY_NOTICES.md`.
