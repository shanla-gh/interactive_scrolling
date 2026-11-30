# Media and session security — Brief 013 (M98), updated in Brief 014 (M111)

What protects each kind of data that leaves the computer in a Doomscroll Together session.

## 1. Summary

| Channel | Carries | Authenticated | Encrypted | Allowed networks |
|---|---|---|---|---|
| Co-op session (WebSocket, session port) | names, gesture requests and results, shared-control state, gaze positions (with consent), Shared Feed state (with consent) | yes: HMAC-SHA256 per message, session key | **no** in 0.13; **yes, TLS 1.3, from 0.14** (below) | private networks only (local, VPN, this computer); public addresses refused |
| Gaze positions (inside the session) | relative point inside the Short | yes | no in 0.13 (VPN or one computer only); **yes from 0.14** | 0.13: VPN, loopback; **0.14: every private network** |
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

* *(0.13; resolved in 0.14, see below)* **The Co-op session channel is not encrypted.** A network observer on the same private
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


## Brief 014 update: the whole session is encrypted (Co-op protocol 2)

### Channel inventory (0.14.0b1)

| Channel | Confidentiality | Integrity | Peer authentication | Replay protection | Permission enforcement |
|---|---|---|---|---|---|
| Lobby / handshake (hello, challenge, auth, welcome) | **TLS 1.3** | TLS + HMAC | invitation-code HMAC, **bound to the certificate fingerprint** | nonces from both sides | Host approval required before any action |
| Participant identity (names) | TLS 1.3 | TLS + HMAC | as above | sequence numbers | name rules, approval |
| Control requests and acknowledgements | TLS 1.3 | TLS + per-message HMAC (session key) | session key | strictly increasing sequence, 3 s staleness check | shared-control permission checked at the Host |
| Playback sync (Shared Feed) | TLS 1.3 | TLS + HMAC | session key | revision numbers (older ignored) | sent only with the Host's agreement; video id validated |
| Gaze positions | TLS 1.3 | TLS + HMAC | session key | sequence | both consents; context check; bounded rate |
| Heartbeats (ping / pong) | TLS 1.3 | TLS + HMAC | session key | sequence | – |
| Reconnection | TLS 1.3 (a new handshake) | as above | the same code and binding | new nonces | a returning approved name rejoins |
| Webcam media (port + 1) | TLS 1.3 | TLS + per-packet HMAC | media key + fingerprint binding | sequence | each side's own sharing choice |
| Shared Feed player control (app ↔ player process) | loopback only | – | one-time token | – | local process only |
| Voice, text chat | not implemented | | | | |

### How

* The Host creates a fresh self-signed ECDSA P-256 certificate per session and serves the
  session WebSocket over TLS 1.3 (`wss://`). The Guest reads the certificate's SHA-256
  fingerprint. Its authentication MAC (keyed by the invitation code) covers that fingerprint,
  and so does the Host's welcome MAC. A relay presenting its own certificate cannot produce or
  verify these MACs, so authentication fails. There is no certificate authority: the trust
  anchor is the invitation code, which the Host passes to the Guest out of band.
* **No downgrade:** the Host serves TLS only. A plain client cannot open the session (test).
  Without the `cryptography` library no session can be created. A 0.14 Guest meeting an older
  (plain) Host is told that both computers need 0.14.
* **TLS 1.3 session tickets are disabled** on both channels. With them, 3 of 40 sequential
  connects on Windows stalled until the open timeout; without them 200 of 200 connected
  (median 25 ms, max 36 ms; `reports/b14/session_tls_stress.txt`).
* **Gaze on a local network (CP 111.4):** the session is now encrypted and peer-bound on
  every private network, so gaze sharing no longer requires a VPN. Unchanged: explicit consent
  on both sides, immediate revocation, video-context validation, bounded updates, no eye images,
  no calibration, no history sent.

### Automated security checks (not an external audit)

| Case | Test |
|---|---|
| Unauthorized participant (wrong or no code) | `test_unauthenticated_clients_cannot_send_actions`, wrong-code tests |
| Active intermediary (another certificate) | `test_session_is_encrypted_and_bound_to_the_certificate`, `test_a_relay_with_another_certificate_is_refused` (media) |
| Downgrade to plain WebSocket | `test_plain_unencrypted_clients_are_refused`, `test_a_plain_client_cannot_talk_to_a_tls_server` |
| Replay, duplicate sequence, forged messages | `test_forged_or_replayed_messages_close_the_connection` |
| Stale command | stale-request test (3 s) |
| Oversized / invalid payload | protocol tests (`MAX_MESSAGE_BYTES`, validation) |
| Permission revocation, session end, unexpected disconnect | Co-op and Shared Feed tests |
| Connection reliability | `test_repeated_encrypted_connects_never_stall` |

These are automated checks on one computer. **No external security audit** and no
two-computer test have been done.

### Remaining risks

* The invitation code is the only trust anchor: whoever has it before the Guest joins can
  impersonate the Guest (approval is still required) or the Host (to a Guest typing that code).
* Internet use still needs a private VPN: public addresses are refused, and there is no relay.
