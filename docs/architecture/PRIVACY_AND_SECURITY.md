# Privacy and security (state at Brief 011)

Everything runs on the user's computer. The app has no account, no server, no analytics
upload and no telemetry. This document lists what is processed, what is stored, what can
leave the computer, and the protections around each.

## Camera and face

| Data | Where it goes | Kept |
|---|---|---|
| Camera frames | hand model, optional segmentation and face models, the camera view | memory only, the newest few frames |
| Face landmarks (478 points), blink scores, head angles | eye overlay, clown, eye analytics, gaze engine | memory only, newest result |
| Gaze features, gaze point, trail | gaze display | memory only (trail: last 0.3-5 s) |
| Heatmaps (yours, your friend's) | drawing over the Short | memory only; cleared on a new Short, on *Reset heatmap*, on exit |

No camera image, face image, landmark array or gaze history is written to disk or sent
anywhere by the app.

## Stored on disk (`%LOCALAPPDATA%\interactive_scrolling`)

| File | Content |
|---|---|
| `settings.json` | settings, including the gaze view, opacity, sharing consent |
| `gaze_calibration.json` | the personal gaze model's parameters (a few numbers per axis), the screen and camera it applies to, aggregate accuracy figures. No images, landmarks or observations. *Delete calibration* removes it. |
| analytics database | daily totals (scrolling time, gestures, optional eye estimates: screen-facing, looking-away and unknown time, blinks). No gaze positions. Clearable in Settings. |
| `diagnostics/` | only when *Copy diagnostics* is used: settings, timings, outcomes. **No gaze, heatmap or calibration data** (tested: `test_the_standard_diagnostics_export_contains_no_gaze_data`). |

Developer and Director tools write only when started explicitly, into the repository's
ignored folders: `scripts/record_gaze.py` -> `recordings/gaze/` (eye feature numbers and the
dot positions; never images; new file per session, never overwritten), the landmark recorder
-> `recordings/`, benchmarks -> `reports/`, screenshots -> `screenshots/`. None of these
folders is committed (`.gitignore`).

## What can leave the computer

1. **Browser extension <-> app:** a local WebSocket on 127.0.0.1 with a pairing token; the
   preview pictures of the Short tab and action results. The Short's video id stays in the
   app's memory as a salted hash only (for heatmap resets).
2. **Doomscroll Together** (only while a session exists, only to the approved friend):
   * actions requested by the guest (`next`, `previous`, `pause`) and their results;
   * **gaze sharing, if both switched it on:** one position on the Short (two numbers with
     3 decimals), an inside flag and a Short counter, at most 10 per second, guest -> host.
     Never images, landmarks, head angles, calibration data, screen contents or the Short's
     identity. Protocol: `docs/architecture/COOP_GAZE_PROTOCOL.md`.

## Gaze sharing safeguards

* Off by default on both sides; each person's own switch; either can stop it at any time.
* Enabling eye tracking never shares anything.
* Only over an encrypted private network (100.64.0.0/10, for example Tailscale) or on this
  computer. The Doomscroll Together session is authenticated (HMAC, sequence numbers) but not
  encrypted, so on an ordinary Wi-Fi gaze sharing stays off and the app says why.
* The host validates every position (range, consistency, rate, age, Short context) and the
  result can only be drawn; it cannot reach the action dispatcher.
* The app installs no VPN and changes no firewall rule, router or account.

## Security summary

| Surface | Protection |
|---|---|
| Browser bridge | localhost only, pairing token, origin checks, protocol version, message schema |
| Doomscroll Together | private addresses only (others closed before the handshake), 80-bit session code never sent, mutual HMAC challenge-response, signed sequence-numbered messages, 2 KB limit, strict schema, approval, rate limits, five invalid messages close the connection |
| Gaze messages | as above, plus the sharing rules; display only |
| Updates / downloads | none at runtime except the model files on first setup (checked by size and hash) |

## Limits

* The Doomscroll Together session is not encrypted by the app; confidentiality of gaze
  positions relies on the VPN. Actions on a LAN are visible to others on that network
  (they contain nothing secret).
* The friend sees your gaze point in the host's shared window: it is an estimate and may be
  wrong; it is still personal behaviour data, which is why sharing is opt-in on both sides.
