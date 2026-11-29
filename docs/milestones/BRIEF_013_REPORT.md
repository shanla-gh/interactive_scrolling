# Engineering Brief 013: report

Motion Engine 3.0, independent media architecture and gaze intelligence. Version 0.13.0b1
(beta, not released). Start: `701ae3e` (0.12.0b1). Status labels: **implemented**,
**automatically tested**, **real-recording verified**, **independently evaluated**, **human
verification pending**, **physical hardware verification pending**, **experimental**,
**blocked**, **rejected**, **unresolved**.

> **Motion Engine conclusion: MOTION ENGINE TARGETS NOT MET — FURTHER OPTIMIZATION REQUIRED**
>
> **Overall product readiness: NOT READY FOR PUBLIC RELEASE — DIRECTOR VALIDATION AND A
> DEDICATED MOTION RUN ON NEW RECORDINGS REQUIRED.** The improvements in this brief are real,
> but they are measured only on development data and on one computer.

## A. Motion Engine

**1. Original architecture (0.12.0b1).** One `DirectionalSwipeRecognizer` per control style,
with detectors for the finger (index fingertip of a pointing hand), the hand (shape-free),
the fist and the palm. A stroke starts above a start speed, is measured from where the point
last rested, and commits its direction at once. It is confirmed at the distance threshold if
the peak speed, direction ratio, pose fraction and duration pass, and rejected otherwise.
After a **confirmed** swipe, a 1.2 s return memory treats opposite strokes as its return.
Quick Calibration could set the up, down and side distances and a speed floor separately.
(`MOTION_FAILURE_ANALYSIS_013.md` §1.)

**2. Failure mechanisms.**
- (A) No cycle after a *rejected* outward stroke.
- (B) The personal calibration made down far easier than up.
- (C) Fast flicks are rejected as NOT_ARMED after tracking loss, or for pose loss, and fail
  at low frame rates.

**3. Why upward finger gestures were missed.** Two reasons:
- With the Director's calibration (up 0.79, down 0.5 palms, speed 1.2), a downward wind-up or
  return before an up qualified as Down and opened a return cycle. The real Up was then
  suppressed as *its* return.
- Separately, fast ups are rejected as NOT_ARMED (the hand was re-acquired while moving) or
  for pose loss in motion blur.

On development data with that calibration: finger up **4/8 correct, 4 wrong** (default
settings: 8/8). All four failures are the prompted ups of recording 053533: 0 Up and 4 Down on
0.12, 4 Up and 0 Down on 0.13 (evidence item 1).

**4. Why natural downward returns were recognised.** The return memory existed only for
confirmed strokes. When the up was rejected (too short, pose partly lost), its return was a
fresh stroke and qualified as Down.
- Real sessions (local analytics, 11 sessions): 77 of 258 confirmed swipes came within 1.5 s
  of a *rejected* opposite candidate (unlabelled, so these are candidates, not proven
  errors), against 1 after a confirmed opposite swipe.
- Synthetic reproduction: 0.12 gives Down; 0.13 gives no command.

**5. Alternative tracking technologies investigated.**
- Camera modes: every mode delivers about 30 fps. DirectShow claims 60 or 120 but does not
  deliver them, so a higher frame rate is not possible on this hardware.
- Tracked points compared on the development recordings (fingertip, DIP, PIP, MCP, wrist,
  palm, fingertip relative to the palm or MCP).
- A different hand model was **not** evaluated. It would change the minimum hardware, which
  needs a demonstrated gain and approval first.

**6. Finger-focused feature comparison.** Signal-to-noise (stroke amplitude ÷ rest jitter):
- Fingertip: 51.7 on the steady recording and 10.3 on the noisy one.
- Fingertip relative to the palm: **104.6** on the steady recording but **4.1** on the noisy
  one.
- On the noisy recording the PIP joint is best (14.4).

**7. Whole-hand feature comparison.** On the fist recording (s5_right) the MCP reaches 131
and the palm 107, against 39 for the fingertip. On s5_left every point is about 6–8.

**8. Selected architecture (0.13.0b1).**
- The detectors keep their own points: no single point is best everywhere.
- Added: (a) **motion-cycle memory for missed finger strokes** (E1e) and (b) **bounded
  personal calibration** (E2i).
- Explanations now say when a return after an unfinished swipe was ignored.

**9. Rejected approaches.**
- E1, E1b, E1c (worse; see the ledger).
- E2b (no effect).
- **E2e**: equal numbers, but its 0.7-palm floor locks out short deliberate swipes.
- A global switch to the relative fingertip signal (bad when tracking is noisy).
- No new model (not justified).
- All are recorded with numbers in `MOTION_EXPERIMENTS_013.md`.

**10. Motion-cycle design.** A rejected outward **finger** stroke (too short, pose, too long)
opens a cycle if all of these hold:
- it reached ≥ 0.5 × the distance;
- it held the pointing pose (origin and ≥ 50 % of its frames);
- it reached the minimum peak speed;
- it does not overwrite an open cycle.

Then:
- The opposite stroke is a return. Returns are followed while they move, and ignored when
  they stop.
- A deliberate reversal, past the stroke's start by 1.0 × the distance, ends the cycle and
  counts as a new stroke.

**11. Return suppression results.**
- Synthetic: the missed-up-then-return case gives **no command** (0.12: Down).
- Development data: opposite commands inside prompted finger and open-hand segments, with the
  Director's calibration, 8 → **0**.
- Real recordings containing a missed stroke and its return: **none exist yet**.

**12. Deliberate reversal results.**
- Synthetic: a deliberate Down after a missed Up is still recognised.
- Development data reversal rows: up 4/4; down 4/4 → 3/4 (default settings: 3/4 both before
  and after).

**13. Fast-flick results.** Unchanged and **unresolved**:
- 15 fps (synthetic): 9 wrong in every variant;
- NOT_ARMED after tracking loss is kept for safety;
- labelled flick recordings are needed (session 13 prompts).

**14. Repeated-gesture results.**
- Synthetic: repeated ups with natural returns give one Up each.
- Development data: duplicates 8 → 7 (personal), 6 (default).

**15. Per-direction recall** (development data, after, both profiles): up 17/20 (0.85),
down 24/30 (0.80), left 11/14 (0.79), right 13/14 (0.93). Target 0.95: **not met**. The
shortfall is mainly fist strokes and reversal rows.

**16. Per-direction precision**: 0.85 / 0.80 / 0.79 / 0.72–0.77 (before, personal: 0.72 /
0.71 / 0.61 / 0.63). Target 0.95: **not met**.

**17. Wrong-direction classifications**: personal 9 → **1**, default 1 → 1 (the remaining one
is a fist down). Target zero: **not met**.

**18. Duplicate recognition**: 7 (personal) and 6 (default). Target zero: **not met**.

**19. Negative activity**: 11 commands in 249 s (personal before: 13). Target: zero in
≥ 30 minutes. **Not met**, and only 4 minutes of such data exist.

**20. Camera frame-rate investigation**: about 30 fps delivered in every mode
(`camera_modes.json`). 60 fps is not available on this webcam.

**21. Recognition latency**:
- Confirmation (stroke + decision): median 0.24–0.26 s, p95 0.78 s (development replay,
  n = 71–72).
- Engine decision delay after the stroke qualifies: median 459 ms, p95 607 ms (full-app
  replay, n = 12).
- Target p95 < 200 ms: **not met**. The wait separates strokes from returns and was not
  changed.

**22. End-to-end interaction latency** (full-app replay):
- capture → recognition, 10.1 ms median;
- plus the decision delay above;
- dispatch → verified result, 150.6 ms (the scripted 150 ms browser);
- result → UI thread, about 1 ms.

A real browser adds its own time (Brief 012: real YouTube actions verified; not re-measured).

**23. Resource consumption**:
- App CPU 2.3–4.1 % of the machine across modes, RSS 258–445 MB;
- processing at the full rate in every scenario;
- one intermittent stall (`PERFORMANCE_013.md`).

**24. Dataset separation**: all motion numbers come from the four **development** recordings
and synthetic degradations of them. The lab is now pinned to those four files. Synthetic
unit tests are reported separately.

**25. Independent evaluation status**: **none**. The Brief 013 recording session (right,
left, held-out) is ready (`BRIEF_013_VALIDATION.md` §2).

**26. Remaining motion limitations**:
- fast flicks after tracking loss and with pose blur;
- the 15 fps behaviour;
- fist recall (3/8 to 7/8 per direction);
- duplicates and negative-activity commands;
- the decision delay;
- recall and precision below 0.95;
- no independent data.

**Answers.**
- *Does prioritising the finger improve recognition?* On the steady recording, the fingertip
  (and especially its position relative to the palm) is the cleanest signal. On the noisy
  one it is worse than the knuckle and palm. Finger-first helps only when the finger is
  tracked well, so the selected engine keeps per-detector points and puts the new cycle
  memory on the finger detector.
- *Is the finger-prioritised approach superior to the previous engine?* With the Director's
  calibration, yes on development data (wrong 9 → 1, finger up 4/8 → 8/8). With default
  settings it is identical. This is not independently shown.
- *Are missed ups followed by wrong downs resolved on representative data?* Resolved
  synthetically, and the symptoms are gone on the development data. **Not shown on
  representative new data**, because none exists yet.
- *Can deliberate reversals still be recognised?* Yes: synthetic test, and reversal rows
  7/8 to 8/8 on development data.
- *Does the system feel responsive without excessive false positives?* Not measurable without
  the Director. On the replay: decision delay median 459 ms, and 11 commands in 4 minutes of
  negative activity. Probably not yet.
- *What remains unresolved?* See point 26.
- *Is another dedicated Motion Engine run necessary?* **Yes.** It should be driven by the
  Brief 013 recordings, with a held-out session.

## B. Gaze

- **Root cause of the Normal Mode issue**: gaze was mapped only onto the app's own preview. In
  Normal Mode the Short is in the browser window, so every point was "outside"
  (`GAZE_NORMAL_MODE_ANALYSIS_013.md`).
- **Half-screen results**:
  - synthetic geometry test at 125 % scaling: inside points map to the Short and accumulate;
    it fails on the old code;
  - real Chromium: the extension reports the geometry.
  - The Director's live check is pending.
- **Coordinate mapping fixes**: extension 0.6.1 reports window position, size and zoom;
  conversion to logical screen pixels; target = the app preview when the app is active,
  otherwise the browser's Short; diagnostics counters.
- **Estimator improvements**:
  - the eye-detail inputs carry the vertical signal (without them: 0/8 thirds);
  - the eye-disagreement gate is now 0.25 (it rejected 21 % of observations inside the
    Short);
  - the 1280-px input lowers the horizontal error (43 vs 73 px) but not the median, and is
    not selected.
- **Real-data accuracy** (fresh protocol-2 recording, the Director, one session): Engine 2.0
  **112 px** median fixation error (Brief 011: 426), per-sample 120 px (p90 239).
- **Vertical / horizontal errors**: y 56.6 px and x 72.6 px median absolute. Vertical thirds
  **7/8**, 3 × 3 regions 6/8. Inside the Short: 0.084 of the Short, thirds 9/12.
- **Tracking coverage**:
  - the evaluation fixations: 1.0;
  - shown during 94 % of transitions, 62 % of head movement, 52 % at a far distance;
  - **shown during 26 % of look-away time** (false display).
- **Independent evidence**: the new recording was independent for the estimator comparison.
  The 0.25 gate was then chosen on it, so 0.25 results are development results. No second
  person, lighting condition or session.
- **Should gaze remain hidden in public builds?** **Yes.** The flag is implemented
  (`build.ps1 -PublicBuild`).

## C. Multiplayer and media

- **Official YouTube policy findings**: quoted with sources in `SHARED_FEED.md` §1 (Terms of
  Service, Required Minimum Functionality, Developer Policies III.C.1, IFrame API).
  - Allowed: embedding in the official player and the documented play / pause / seek calls.
  - Forbidden: retransmission, overlays over the player, autoplay when it is not visible, and
    more than one autoplaying player.
  - Policy III.I was only partly read verbatim: **review needed**.
- **Shared Feed decision**: host-authoritative playback state (video id, paused, position),
  signed, sent only with the Host's agreement. The Guest plays it **from YouTube** in the
  official IFrame player (Qt WebEngine). No retransmission.
- **Prototype results**:
  - 5/5 public Shorts played embedded;
  - first playing 0.65–2.2 s; pause 0.03 s; resume 0.28–0.30 s; seek ±0.4 s after 0.5 s;
  - the widget follows play, pause and the next Short, and stops when sharing stops;
  - 8 automated tests.
  - **Prototype only**: WebEngine is not packaged (about +350 MB uncompressed; your
    decision).
- **Encryption implementation**: TLS 1.3 for webcam media, a per-connection certificate,
  and the fingerprint bound into the HMAC handshake (RFC 5929 style). A relay was refused in
  the tests. Cipher measured: `TLS_AES_256_GCM_SHA384`. No custom cryptography. The session
  channel itself is still **unencrypted** (`MEDIA_SECURITY.md`).
- **Webcam performance**:
  - loopback, two processes: 23.75–24.2 fps each way (Brief 012: 8.6), frame age p95 3.4 ms,
    470 kbit/s;
  - full app with both cameras: 24.1–24.2 fps received;
  - background-removed mode limited by the 15 fps segmenter.
- **Physical two-computer verification**: **not done** (not authorised). All results are from
  one computer.
- **Remaining Discord dependency**: none for the camera. **Voice** still needs Discord (or
  similar): there is no voice channel. Without packaged WebEngine, watching the Host's feed
  still needs screen sharing.
- **Remaining Tailscale dependency**:
  - webcam media: **no longer needed** on a private LAN (TLS);
  - gaze sharing: still requires an encrypted VPN or one computer;
  - internet sessions: still need a VPN (no relay, public addresses refused).
- **Readiness for voice chat and Dual Feed**: **not ready**.
  - Voice needs an audio transport with encryption. TLS on the media channel is a base, but
    echo cancellation and jitter handling are not available (WebRTC remains the candidate).
  - Dual Feed depends on the Shared Feed player being packaged and on two-computer
    verification.

## D. Product and delivery

- **Custom effects**: **deferred**, architecture only (`CUSTOM_EFFECTS.md`), as the Brief
  requires while P0 is unresolved.
- **Roadmap**: product identity (YouTube-focused social app with CV interaction) and the
  preserved future roadmap are in `ROADMAP.md`. Distribution: `DISTRIBUTION_STRATEGY.md`.
- **Test totals**: see the delivery section below.
- **Unexpected failures**: see `INTEGRATION_AUDIT_015.md` (defects found and fixed;
  intermittent stall; a transient media handshake log).
- **Audit findings**: `INTEGRATION_AUDIT_015.md`.
- **Git commits, CI, push, installer, evidence, commands**: below.
- **Director validation checklist**: `BRIEF_013_VALIDATION.md`.
- **Recommended next brief**: a dedicated Motion Engine run on the Brief 013 recordings
  (right, left, held-out):
  - fast flicks after tracking loss;
  - pose loss in flicks;
  - 15 fps;
  - fist recall;
  - duplicates;
  - the decision delay.

  Then a second protocol-2 gaze session (held out), TLS for the session channel, and the
  WebEngine packaging decision.

### Feature status

| Feature | Implemented | Auto-tested | Real-recording verified | Independently evaluated | Human pending | Hardware pending | Notes |
|---|---|---|---|---|---|---|---|
| Motion-cycle memory | yes | yes (synthetic) | no matching segment | no | yes | – | experimental in effect |
| Bounded calibration + v6 migration | yes | yes | yes (development) | no | yes | – | |
| Return explanation | yes | yes | – | – | yes | – | |
| Fast flicks | – | – | – | – | – | – | **unresolved** |
| Normal Mode gaze mapping | yes | yes (synthetic geometry, real Chromium) | – | – | yes | – | |
| Gaze feature flag | yes | yes | – | – | – | packaged build | |
| Eye-disagreement gate 0.25 | yes | yes | yes (development) | no | yes | – | |
| Shared Feed | prototype | yes | real YouTube, one computer | – | yes | two computers | **experimental**; not packaged |
| TLS webcam media | yes | yes | loopback | – | yes | two computers | |
| 24 fps webcam | yes | yes | loopback | – | yes | two computers | |
| Custom effects | – | – | – | – | – | – | **deferred** |
| WebRTC / voice | – | – | – | – | – | – | not started |
| Session-channel encryption | – | – | – | – | – | – | **unresolved** |

## Delivery

**Tests.**
- Full suite, three runs on the motion / gaze / media code: **976 passed, 0 failed, 6 skipped**
  each, exit 0.
- Final run after the last changes: **977 passed, 0 failed, 6 skipped**, exit 0.
- Exit codes are written directly to `reports/b13/suite_exit_codes.txt`.
- The 6 skipped tests need flags. They were run separately:
  - hardware (real webcam): **5/5**;
  - real YouTube: **11/11** (1 run plus 10 repeats).
- Browser fixture tests: 25/25 (inside the suite).
- Gate: no regression in all five configurations.
- Lint and formatting: clean.

**Unexpected failures, all investigated:**
- E1 variants worsened recognition (rejected, ledger).
- A rate-limiter quantisation (fixed).
- The embedded player re-reported "loading" after a stop (fixed).
- An "opening handshake failed" log in the Studio benchmark: a harness thread race, fixed, gone
  on re-run.
- One intermittent UI stall (507 ms) in the first gaze + heatmap run: not reproduced in two
  re-runs, **unattributed**.
- The first 0.13 package pulled in Qt WebEngine (666 MB): excluded, rebuilt at 378 MB.

**Installer and package.**
- 161.5 MB zip.
- Packaged `--self-test` with an empty data folder: **PASS**, including media encryption.
- With the public flag: PASS, gaze hidden.
- Unsigned. Clean-machine test not done.
- See `WINDOWS_DISTRIBUTION.md`.

**Commits** (on `701ae3e`): `c33d608`, `c6eccfd`, `c0fc824`, `ff70f1b`, `b715947`, `2f19b3c`,
`24e5f76`, `94e4b52`, `70a979c`, `5b88da7`, `217cd75`, `b005be4`, `a411e97` and the final
documentation / packaging commit. Owner's Git identity, no assistant attribution, no
force-push.

**Push and CI.**
- **Not pushed yet:** the push from this session was blocked by the local permission system. The commits are on local `main`; push with `git push origin main` (normal push, no force).
- CI status could not be read from this computer: the repository is private and the GitHub
  CLI is not installed.
- Check it at https://github.com/shanla-gh/interactive_scrolling/actions.

**Evidence** (local, never committed):
- `screenshots\brief013\` (26 files covering the 30 items, with `INDEX.md`; synthetic items
  labelled);
- `reports\b13\`: lab, trace, features, camera, gaze evaluation and research, embedded
  player, media runs, modes and stall runs, gate, suite logs, hardware, live runs, build logs,
  self-test.

**Extension:** reload required (0.6.0 → 0.6.1).

**Update commands, recording commands and the Director checklist:**
`docs/milestones/BRIEF_013_VALIDATION.md`.

**Not deleted:** the 219 `is-*` temporary folders (372 MB), pending your instruction. The
self-test folders created in this brief were removed.
