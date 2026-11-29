# Engineering Brief 011 - report

Gaze Intelligence, Live Heatmap, Multiplayer Visualization & Public Beta Foundation.
Version 0.11.0b1 (beta, not released). Dates: 2026-11-29.

## 1. Executive summary

Interactive Scrolling now estimates where the user looks on the screen and shows it on the
YouTube Short as a point, a trail and a time-weighted heatmap, and can share it with a friend
in Doomscroll Together. Everything stays passive and display only. The engine is a calibrated
physical-ray model selected from seven candidates on a synthetic benchmark; calibration and a
separate accuracy check are in the app; the heatmap resets on a verified new Short; sharing
needs both people's consent and an encrypted private network. A Director recording tool,
gaze endurance (20 min, bounded memory), a resumable endurance queue and a per-user installer
were added. All automated checks pass. **No person was measured**: the real accuracy, a
two-computer session, the long real-camera runs (not authorized) and Chrome remain.
Decision: **PARTIALLY READY - SPECIFIC GAZE, MULTIPLAYER OR HARDWARE VERIFICATION REQUIRED**.

## 2. Starting repository state

`c634f52` (0.10.0b1), CI green. Baseline: 849 passed, 6 skipped (exit 0); gesture gate: no
regression in all five configurations (`reports/b11_baseline_*.txt`). Gaze at the start:
camera-space eye vectors and an in-app affine accuracy check (Brief 010); no screen point, no
heatmap, no sharing.

## 3. Milestone and checkpoint tracker

| Milestone | Status |
|---|---|
| M66 eye engine audit, baseline, failure mechanisms | done (sections 4-5) |
| M67 gaze estimation engine (features, head pose, binocular, filtering) | done |
| M68 calibration and separate accuracy check | done |
| M69 video-coordinate mapping | done |
| M70 live marker and trail | done |
| M71 heatmap (accumulation, resets, visual quality) | done |
| M72-M73 Doomscroll Together gaze (viewing region, protocol, consent, security, heatmaps) | done; two computers not tested |
| M74 settings, diagnostics, themes | done |
| M75 motion protection and performance combinations | done (gate clean, 15 scenarios) |
| M76 endurance: resumable queue + gaze endurance | done; runs B-F **blocked** (no authorization) |
| M77 distribution, installer, signing, Chrome, crash and recovery | done where feasible; Chrome manual, unsigned |
| Gaze debugging and recording tools | done |
| Integration Audit 013 | done |
| Screenshots (22 types) | done (synthetic, labelled) |

## 4. Existing gaze-engine audit

Brief 009/010 provided: MediaPipe Face Landmarker (478 landmarks incl. iris, blink
blendshapes, transformation matrix) in a 15 fps worker; head yaw/pitch from the matrix, roll
from the eye corners; per-eye iris offsets in eye widths; a camera-space gaze direction
(head + asin(offset/0.42)) for drawing; a quality heuristic; an affine iris-offset-to-screen
accuracy check. Reusable: landmarks, offsets, head angles, the worker. Not reusable as screen
gaze: the camera-space vectors (no screen geometry) and the affine check (head movement
breaks it, section 5).

## 5. Gaze failure mechanisms (synthetic, `benchmark_gaze.py`)

Head translation and rotation change the iris offset for the same screen point (affine
regression error 171 -> 322 px after a 5 cm move); distance scales the offsets (243 px at
70 cm); a camera beside the screen skews both axes; half-closed eyes move the lid reference;
blinks and low light produce noise and invalid observations (low light: calibration refused
for 5/5 subjects); single observations are noise-dominated (250-300 px). Mirroring is a
display concern only (features use the unmirrored frame). With zero noise the physical model
reaches 36 px per observation and 11 px per fixation: landmark noise, not the geometry, limits
accuracy.

## 6. Algorithms evaluated

Seven estimators (physical ray, geometric, affine, affine + position, quadratic + position,
per-eye binocular, 3 x 3 region classifier), cross-validated model selection, 5-dot
calibration; seven filters (none, EMA 0.15/0.30 s, median 7, One Euro, constant-velocity
Kalman, fixation filter and three variants), with and without separate head smoothing; eye
agreement thresholds 0.10/0.18. Seven conditions x five simulated subjects.
`docs/benchmarks/GAZE_BENCHMARK_011.md`.

## 7. Selected algorithm and justification

**Physical ray + fixation filter.** Fixation error 116 / 119 / 157 / 138 px (still / moved /
turned / far) where the affine fit gives 171 / 322 / 183 / 243 px; inside the Short 0.78
region accuracy and 0.15 of the Short's size when still (affine 0.44, 0.19). It keeps head
and eye contributions apart, so moving does not invalidate the calibration.

## 8. Rejected algorithms

Affine and quadratic regressions (head movement), head-pose regression terms (rotation and
distance), per-eye models (40-60 % observations lost), region classifier (collapses with
movement), 5-dot calibration (524-667 px after moving), strict eye agreement 0.10 (44 %
rejected), One Euro (jitter), Kalman (lags saccades), separate head smoothing (no consistent
gain).

## 9. Eye feature extraction

Per eye: horizontal iris offset along the corner line, vertical offset from the lid midpoint
(eye widths), openness (1 - blink score). Per face: yaw, pitch, roll, face position, face scale.
Quality gate: openness >= 0.45, face scale >= 0.05, |yaw| <= 35, |pitch| <= 30 degrees, eye
disagreement <= 0.18, with the reason reported (`gaze/features.py`).

## 10. Head-pose compensation

Explicit: the ray starts at the eye position derived from face position and scale (IPD prior
6.3 cm) and its direction adds the head angles to the eyeball rotation; calibration includes a
3 s head sweep with fixed eyes, which reduced still / moved error from 162 / 173 to 116 / 119 px.

## 11. Binocular gaze handling

Both eyes' offsets are averaged after the agreement check (0.18 eye widths); strongly
disagreeing eyes (a tracking error or a blink of one eye) are rejected, not averaged.

## 12. Temporal filtering

Fixation filter: mean of the current fixation (<= 1 s); new fixation after two samples beyond
350 px or the mean of four beyond 210 px, both scaled with measured noise; gaps > 0.35 s
restart. Low noise: 86 px steady, 24 px jitter, 0.13 s latency (unfiltered 155 / 158 px).

## 13. Calibration workflow

Settings -> Eye tracking -> Calibrate: 9 dots (1.6 s, first 0.6 s skipped) + head sweep,
~25 s; MAD outlier removal; >= 4 observations per dot and >= 7 of 9 dots or a refusal with
reasons; leave-one-dot-out estimate shown as such; stored per screen and camera with
invalidation reasons; delete. `docs/guides/EYE_CALIBRATION.md`.

## 14. Available accuracy evidence

Synthetic only (section 7; per observation 270 px median). Synthetic end-to-end in the app
(gaze endurance, simulated face, real calibration and check): 42 px fixation median, 35 px on
the Short grid. **No human measurement.** Synthetic results are not evidence of human
accuracy.

## 15. Remaining physical validation requirements

The Director's calibration and accuracy check, 2-3 `record_gaze.py` recordings (glasses,
light), the head-movement and distance behaviour on a real face, low light on a real camera,
and a judgement whether the point is useful (`BRIEF_011_VALIDATION.md`).

## 16. Video-coordinate mapping

Global logical pixels -> preview widget -> `PreviewView.frame_rect()` -> `u, v` with an inside
flag; outside is shown as "outside the video" and not counted; no estimate is invalid.
Display scaling via Qt logical pixels; tested with offsets and scaling.

## 17. Live gaze marker

Green ring with a cross and *You* label, an uncertainty disc from the accuracy check; hidden
after 0.5 s without a usable estimate; never extrapolated.

## 18. Gaze trajectory

The last 0.3-5 s (setting), fading with age, broken at gaps (no line across a blink). A
drawing bug (an unsupported `QPen` keyword made the trail draw nothing) was found in the
screenshot review and fixed with a pixel test.

## 19. Heatmap architecture

27 x 48 grid over the Short, Gaussian kernel sized from the measured error, separate maps for
you and your friend, image rebuilt only on change. `docs/architecture/HEATMAP.md`.

## 20. Heatmap accumulation and reset behavior

Time-weighted (0.659 vs ideal 0.667; frame-rate independent); current-Short mode resets on a
**verified** video identity (salted hash of the preview tab's video id); recent mode decays
with a 20 s half-life (0.500 after one); manual reset; mode change resets.
`docs/benchmarks/HEATMAP_BENCHMARK_011.md`.

## 21. Heatmap visual quality

Review of rendered screenshots found blocky cells (9 x 16) and a tint over the whole Short;
changed to 27 x 48 cells, low densities transparent, alpha growing with density; opacity
10-90 %.

## 22. Multiplayer gaze architecture

Guest -> host only: the host draws both points and heatmaps; the guest sees them in the
host's screen share. Built on the existing authenticated session messages.

## 23. Guest viewing-region mapping

The guest marks the shared Short's rectangle on their screen (translucent overlay, drag,
Enter); the guest's gaze maps into it to give `u, v` on the Short.

## 24. Shared gaze protocol

`gaze_consent` (guest), `gaze_state` (host: share, secure, Short counter), `gaze` (counter,
`u`, `v`, inside, clock). Validation: range -0.5..1.5, consistency, rate, age, Short context.
`docs/architecture/COOP_GAZE_PROTOCOL.md`.

## 25. Network performance

Guest <= 10 messages per second of about 100 bytes; host limit 20 per second. Loopback
20 min: 9,148 accepted, 353 dropped as "another Short", 0 for rate, age or validity.

## 26. Multiplayer timing limitations

The friend's point lags by their camera and estimate (~0.1-0.3 s), the network and the
screen-sharing delay (often 0.2-1 s); 1.5 s grace after a Short change; 1 s staleness.
Frame-accurate synchronization is not claimed. Two computers untested.

## 27. Individual and combined heatmaps

*Mine*, *My friend's*, *Combined*: each participant's map normalized to their own viewing time
before averaging (60 s vs 6 s -> 0.5 / 0.5).

## 28. Consent and privacy

Off by default on both sides; each person's own switch; eye tracking alone shares nothing;
either side stops it at once (marker and heatmap removed). Only positions on the Short travel;
no images, landmarks, head angles, calibration data. Gaze data lives in memory; the standard
diagnostics export contains no gaze data (tested). `docs/architecture/PRIVACY_AND_SECURITY.md`.

## 29. Transport security

The session is authenticated (HMAC, sequence numbers) but not encrypted; gaze sharing is
therefore allowed only for guests on 100.64.0.0/10 (WireGuard VPNs such as Tailscale) or
loopback. The app installs no VPN and changes no firewall rule.

## 30. Settings integration

Settings -> Eye tracking: Tracking; Where you look on the screen (Calibrate, Accuracy check,
Delete); On the Short (view, opacity, trail, heatmap mode, reset); Doomscroll Together
(share, show friend, heatmap view, viewing region, status sentence).

## 31. Diagnostics

Eye tracking tab: gaze state and reason, update rate, valid share, calibration and its
validity, video mapping, heatmap (mode, accumulated time, kernel, paint time), friend's gaze
(last seen, sent, accepted, dropped by reason), errors that switched gaze off.

## 32. Theme compatibility

Settings and overlays rendered in Black, White and Gray (`14_settings_eye_tracking_*`); 19
theme switches during the gaze endurance without stalls.

## 33. Motion regression results

The motion engine and pipeline are unchanged (`git diff c634f52` empty for `gestures/` and
`core/pipeline.py`). Gate: no regression in all five configurations. Full-app replay: the
same 12 gestures in all 15 scenarios, gaze on or off.

## 34. Combined performance measurements

Capture -> recognition about 10 ms median, <= 19.6 ms p99 in every scenario; gaze adds
0.25-0.6 CPU points; gaze layer paint 0.18-1.29 ms median; engine 0.07 ms per face result.
`docs/benchmarks/PERFORMANCE_011.md`.

## 35. Brief 010 endurance status

A (60 min) complete in Brief 010 and recognized by the new queue. **B-F not run: blocked,
because Brief 011 CP 76.3 requires the Director's explicit authorization**, which was not
given. Resources were checked (4.1-5.0 GB free; drive C: was full until the Director approved
deleting 4.1 GB of test-browser leftovers). `scripts/endurance_011.ps1` resumes them safely.

## 36. New endurance results

`gaze_endurance.py`, 20 min, automated synthetic face: memory 290 -> 291 MB (+0.05 MB/min),
every gaze structure bounded, CPU 3.3 %, UI p99 4.9 ms, 2 stalls (start-up 322 ms; one 175 ms
during clown drawing), 17,837 observations; calibration, accuracy check, recalibration, 59
view, 19 theme, 29 Short, 7 heatmap-mode changes, sharing with reconnect. Not a human-use test.

## 37. Windows installer and distribution progress

Per-user `Install.cmd` / `install.ps1` / `uninstall.ps1` (no admin, Start Menu, optional
desktop shortcut, Apps entry, upgrade keeps settings); tested in an isolated location (one
defect found and fixed: earlier shortcuts lost on upgrade). Packaged self-test PASS with an
empty data folder. Signing options and reported costs documented; nothing purchased.
`docs/WINDOWS_DISTRIBUTION.md`.

## 38. Chrome compatibility results

Chrome 158 installed; it ignores `--load-extension` (verified), so no automated Chrome run is
possible; manual checklist prepared. Edge remains the tested browser.

## 39. Crash and recovery findings

| Failure | Behaviour |
|---|---|
| Gaze estimator exception | gaze switched off with the error in Diagnostics; camera, gestures and preview continue (tested) |
| Gaze overlay drawing exception | layer disabled, the Short keeps drawing, error in Diagnostics |
| Face model unavailable | calibration refused with a message; gestures unaffected |
| No face / closed eyes / low quality | states and reasons, marker hidden, heatmap unaffected |
| Calibration screen or camera changed | calibration not used, reason shown |
| Browser disconnect / preview loss | the Short can no longer be verified: in current-Short mode the heatmap starts again (it never mixes Shorts it cannot tell apart); the gaze point continues |
| Co-op disconnect, guest leaves, sharing off | friend's marker and heatmap removed; reconnect resumes (endurance) |
| Malformed or excessive gaze messages | rejected / rate-limited; five protocol errors close the connection (tests) |
| Camera disconnect, app shutdown | existing handling (Brief 007-010 tests) unchanged |
| Calibration result box | could not be closed with Esc or its close button - fixed |
| Saved gaze view at start | face worker did not start - fixed |

## 40. Exact test totals

| Command | Result |
|---|---|
| `ruff format --check`, `ruff check` (src, scripts, tests) | exit 0, exit 0 |
| `pytest` x 3 | 899 passed, 0 failed, 6 skipped each (exit 0); a fourth run after the last changes: the same |
| of which gaze tests | 56 (estimation 15, heatmap 11, recording tools 3, workflow 11, Together gaze 16) |
| of which browser fixture tests | 21 in every run |
| `pytest tests/hardware --hardware` (real webcam) | 5 passed |
| `pytest tests/live --live-youtube` (real YouTube) | 18 / 21 runs passed; 3 failures: first navigation while automated Edge put its own tab in front (page hidden mid-action) |
| Gesture regression gate | no regression in all five configurations (exit 0) |
| Packaged `--self-test` (empty data folder) | PASS |
| Installer test (isolated) | install, shortcuts, Apps entry, self-test, upgrade, uninstall via the Apps command, remove-data: pass after two fixes |

Baseline at the start: 849 passed, 6 skipped; 50 tests were added and 0 removed net
(the Brief 010 gaze-check tests were replaced by equivalents).

## 41. Unexpected failures and resolutions

Real-YouTube test 3/21 failures (automated Edge put its own tab in front; known artifact, more frequent than in Brief 010; not a navigation failure); trail drew nothing (QPen keyword) - fixed; face worker not started for a saved gaze view -
fixed; calibration result box not closable - fixed; benchmark crashes on empty metrics -
fixed; video grid coinciding with calibration points - fixed; clock mismatch between layer and
remote positions - fixed; drive C: full (test-browser leftovers) - contained in profiles,
leftovers deleted with approval; upgrade lost the desktop shortcut - fixed; uninstaller left its temporary copy - fixed.

## 42. Integration Audit 013 findings

`docs/audits/INTEGRATION_AUDIT_013.md`.

## 43. Exact screenshot and benchmark file paths

Screenshots (synthetic, scripted positions; never a real person's gaze):
`screenshots/brief011/final/` - `01_eye_landmarks_and_vectors_straight.png`,
`02_individual_eye_vectors_eyes_left.png`, `03_combined_gaze_head_turned.png`,
`03b_combined_gaze_up.png`, `03c_blink_vectors_hidden.png`, `04a_calibration_dot.png`,
`04b_calibration_head_sweep.png`, `05_accuracy_check.png`, `06_gaze_point.png`,
`07_gaze_trail.png`, `08_heatmap.png`, `09_point_and_heatmap.png`,
`10a_heatmap_opacity_30.png`, `10b_heatmap_opacity_85.png`, `11_heatmap_reset.png`,
`12_gaze_outside_video.png`, `13_tracking_unavailable.png`,
`14_settings_eye_tracking_{black,white,gray}[_lower].png`, `15_diagnostics_eye_tracking.png`,
`16_local_and_friend_markers.png`, `17_heatmap_mine.png`, `17_heatmap_friend.png`,
`18_heatmap_combined.png`, `19_gaze_sharing_consent_on.png`,
`20_guest_viewing_region_setup.png`, `21_gaze_sharing_not_encrypted.png`,
`21b_gaze_sharing_off.png`.
Reports: `reports/b11_gaze_benchmark_final.{json,txt}`, `reports/b11_gaze_filters.json`,
`reports/b11_heatmap.json`, `reports/b11_modes.{json,txt}`,
`reports/b11_gaze_endurance.json`, `reports/b11_tests_run{1,2,3}.txt`.

## 44. Exact gaze recording and evaluation commands

```powershell
.venv\Scripts\python.exe scripts\record_gaze.py --note "glasses, desk lamp"
.venv\Scripts\python.exe scripts\evaluate_gaze_recording.py recordings\gaze\gaze_<id>.json --json reports\gaze_<id>_evaluation.json
```

## 45. Git, push and CI status

See the final delivery message (commits listed in PROJECT_STATUS.md).

## 46. Remaining limitations

Human gaze accuracy unmeasured; two-computer sharing untested; screen-sharing delay unknown;
half-closed eyes and low light weak; endurance B-F not run; Chrome manual; unsigned build;
clean-machine install untested; no independent gesture data; gesture false positives and
15 fps wrong-direction events unchanged.

## 47. Exact PowerShell update commands

```powershell
cd E:\interactive_scrolling
git pull
.venv\Scripts\python.exe -m pip install -e . --no-deps
.venv\Scripts\python.exe -m interactive_scrolling
```

## 48. Browser extension reload requirements

None: the extension is unchanged (0.5.1). Reload only if the app reports it outdated.

## 49. Short consolidated Director acceptance checklist

`docs/milestones/BRIEF_011_VALIDATION.md`: calibrate + accuracy check; watch with point and
heatmap; 2-3 recordings; two-computer gaze over a VPN; authorize B-F; Chrome; installer;
decisions on gaze optimization and signing.

## 50. Recommended focus for the next brief

Evidence decides: if the Director's accuracy check shows the point in the right third of the
Short most of the time, move to **public beta and distribution** (clean machine, signing,
installer, two-computer validation). If not, a **gaze-engine optimization brief driven by the
recordings** (per-person noise, low light, half-closed eyes, a learned appearance model if
needed). Heatmap refinement: low priority (behaves as designed). Multiplayer gaze: validate
on two computers before refining. Additional independent data: needed for both gaze and
gestures. Release stabilization: after the beta decision.

**PARTIALLY READY - SPECIFIC GAZE, MULTIPLAYER OR HARDWARE VERIFICATION REQUIRED**
