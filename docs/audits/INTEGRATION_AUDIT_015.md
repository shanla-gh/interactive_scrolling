# Integration Audit 015 (Motion Engine 3.0, independent media, gaze intelligence - Brief 013)

Date: 2026-11-29. Scope: the whole application at 0.13.0b1. Changes covered: motion-cycle
memory and bounded calibration, the Normal Mode gaze mapping, the gaze feature flag, the
eye-disagreement gate, the Shared Feed prototype, TLS 1.3 webcam media at 24 fps, and the new
return explanation.

| Verdict | |
|---|---|
| Technical verification | Full suite three times: **976 passed, 0 failed, 6 skipped in each run** (exit 0 each, exit codes written directly to `reports/b13/suite_exit_codes.txt`). Final run after the last changes: 977 passed, 0 failed, 6 skipped (exit 0). Hardware (real webcam) 5/5. Real YouTube 11/11. Gate: no regression in all five configurations. Packaged 0.13.0b1 self-test PASS (empty data folder, media encryption ok; public flag: gaze hidden). Lint and formatting clean |
| Motion | **Targets not met** on the development data (recall 0.79–0.93 per direction, 1 wrong, 6–7 duplicates, 11 commands in 249 s of negative activity). The Director's calibration failure is fixed on that data (9 → 1 wrong, finger up 4/8 → 8/8). **No independent motion data** |
| Gaze | Normal Mode mapping fixed (synthetic geometry and real-browser fixture); Engine 2.0 on fresh data: 112 px, vertical thirds 7/8 (n = 8); keep hidden in public builds (flag implemented) |
| Shared Feed | **prototype**: works with the official player on this computer (5/5 Shorts); WebEngine not packaged; not verified on two computers; policy review needed |
| Media | TLS 1.3 verified (cipher recorded); 24 fps on loopback; **two computers untested** |
| Effects | deferred (architecture only) |
| Director validation | **pending** (`docs/milestones/BRIEF_013_VALIDATION.md`) |

## Areas reviewed

| Area | Check | Evidence |
|---|---|---|
| Motion Engine baseline | 0.12.0b1 replayed on all development data and degradations | MOTION_EXPERIMENTS_013 E0 |
| Alternative tracking configurations | finger / hand / fist points compared by signal-to-noise; camera modes probed | `motion_features_013.py`, `camera_modes.json` |
| Adaptive finger tracking / relative finger motion | fingertip relative to palm: 104.6 (steady) vs 4.1 (noisy) - not adopted globally | MOTION_EXPERIMENTS_013 feature study |
| Whole-hand recognition | MCP / palm far cleaner than the fingertip for fist strokes; detectors keep their points | same |
| Fast flicks | NOT_ARMED and pose-fraction rejections traced; 15 fps unresolved | MOTION_FAILURE_ANALYSIS_013 §4 |
| Candidate-level return suppression | E1 to E1e ledger, synthetic reproduction fails on 0.12 and passes on 0.13 | `test_gesture_engine.py` |
| Missed outward movements / deliberate reversals / repeats | synthetic tests; development data has no such segment | same |
| Tracking recovery | NOT_ARMED kept (safety); a ghost-hand rule unchanged | gate |
| Calibration | bounds, v6 migration, notice, reset path; 0.7 floor rejected | `test_calibration.py`, `test_settings_store.py` |
| Negative activity | 11 commands in 249 s (development); no 30-minute data | MOTION_BENCHMARK_013 §4 |
| Browser command execution | 25 browser fixture tests (Chromium with the extension) | full suite |
| Open-palm toggle / half-heart / emergency disable | unchanged code; their unit, integration and browser tests pass | full suite |
| All motion benchmark configurations | gate: recorded, fps20, fps15, drop10, finger-only - no regression | `reports/b13/gate.log` |
| New physical recording evaluation | **none exists** (session 13 prepared) | BRIEF_013_VALIDATION §2 |
| Normal Mode gaze mapping | half-screen at 125 %, rectangle maths, real-browser geometry report | `test_gaze_normal_mode.py`, browser test |
| Gaze Engine 3.0 | eye-detail input study; 1280-px input; gate change on the new recording (disclosed) | GAZE_BENCHMARK_013 |
| Gaze feature flag | engine off, calibration not read, Settings sections and Studio switch hidden, consent off, protocol compatible | `test_gaze_feature_flag.py` |
| Doomscroll Studio | workspace and media tests, display rate ≥ 15 fps (was ≤ 10) | `test_studio_workspace.py` |
| Shared Feed feasibility | policy reading, prototype measurements, message validation, Host's agreement, no message before approval | SHARED_FEED, `test_shared_feed.py` |
| Encrypted transport | TLS round trip, relay refused, plain client refused, LAN only with TLS | `test_studio_media.py`, MEDIA_SECURITY |
| Webcam performance | 24 fps both ways, three runs | MEDIA_TRANSPORT (Brief 013) |
| Permissions / consent withdrawal | sharing off clears the picture (5.6–72 ms), Shared Feed off stops the Guest's player | benchmark, `test_shared_feed.py` |
| Optional local effects | deferred, architecture only | CUSTOM_EFFECTS |
| Three themes / settings persistence | existing theme and settings tests; settings v6 migration | full suite |
| Memory and storage | C: at 96 % (22 GB free) before testing: heavy outputs on E:; no new temp folders left; the 219 old `is-*` folders untouched | this audit |
| Packaging | 161.5 MB zip; cryptography bundled and exercised by the self-test; Qt WebEngine excluded after the first build pulled it in (666 MB); unsigned; no clean machine | WINDOWS_DISTRIBUTION |
| Application shutdown | embedded player shuts down its server; media peers detach; existing shutdown tests pass | full suite |

## Defects found and fixed during the brief

| Defect | Found by | Fix |
|---|---|---|
| A rejected outward stroke left no cycle, so its return became the opposite command | analytics (77 of 258 swipes after a rejected opposite candidate), synthetic reproduction | motion-cycle memory (E1e) |
| Personal calibration could make one direction far easier than its opposite | lab E0 personal (9 wrong) | bounds E2i, settings v6 |
| Normal Mode gaze always "outside" | code review of the mapping target, failing test | browser geometry mapping |
| 21 % of observations inside the Short rejected by the eye-disagreement gate | the new recording | gate 0.25 (development result, disclosed) |
| Studio friend picture capped at 10 fps by the 100 ms tick | measurement | own 30 ms redraw timer |
| Rate limiter turned a 30 fps camera into 15 fps (cap / quantisation) | unit test of the new rate | credit with a 2-frame cap; reset only after a real pause |
| Embedded player reported "loading" again after being stopped | live widget check | ignore page state while stopped |
| First 0.13 package pulled in Qt WebEngine through the Shared Feed player import (666 MB unpacked) | package size check | excluded in the spec; rebuilt at 378 MB |
| Lab globbed `gestures_*.json` (would silently add new recordings to the dataset) | review | fixed development set |
| The return after a missed stroke was explained as "after the previous swipe" | review (CP 96.3) | its own reason and sentence |

## Rejected after experimentation

E1, E1 (0.35 / 0.65 / reversal 0.6), E1b and E1c (they worsened results; see the ledger);
E2b (no effect); E2e, rejected despite good numbers because its 0.7-palm floor locks out short
swipes; the 1280-px gaze input as default (second inference, no median gain); WebRTC for
media in this brief (TLS on the existing transport met the need without +60 MB).

## Open risks

1. **No independent motion evaluation**, and the targets are not met on development data.
2. The 15 fps behaviour and fast flicks after tracking loss.
3. Co-op session channel unencrypted (names, requests, Shared Feed id). Gaze stays VPN-only.
4. Shared Feed: package size (WebEngine), view counts for scripted starts, policy III.I review.
5. Two-computer media and Shared Feed untested.
6. C: drive at 96 %.
7. B–F endurance runs still unauthorised.
