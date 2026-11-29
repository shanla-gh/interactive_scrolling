# Integration Audit 013 (gaze intelligence and public beta foundation - Brief 011)

Date: 2026-11-29. Scope: the whole application after the screen-space gaze engine, the
calibration and accuracy check, mapping into the Short, gaze point, trail and heatmaps,
Doomscroll Together gaze sharing, the Director recording tools, the endurance workflow and
the per-user installer. The motion engine and capture pipeline are unchanged from 0.10.0b1
(`git diff c634f52 -- src/interactive_scrolling/gestures src/interactive_scrolling/core/pipeline.py`
is empty).

| Verdict | |
|---|---|
| Technical verification | **passed**. Full suite three times: 899 passed, 0 failed, 6 skipped in each of three runs, and again in a fourth run after the last small changes (all exit 0; 21 browser fixture tests included in each run) (exit codes written directly, no pipes). The 6 skipped are the opt-in hardware and real-YouTube tests, run separately: hardware 5/5, real YouTube 18/21 runs; the 3 failures were all the first navigation while automated Edge had put its own tab in front (page `hidden` mid-action; the known test-environment artifact of Briefs 008-010), none in the navigation itself. Gate: no regression in all five configurations. Packaged 0.11.0b1 self-test PASS (empty data folder). Lint and formatting clean |
| Gaze | technically complete; **accuracy for people unmeasured** (synthetic evidence only) |
| Doomscroll Together gaze | verified on one computer (loopback, 16 protocol tests, 20-min endurance); **two computers untested** |
| Long sessions | gaze endurance 20 min (automated) bounded; real-camera runs B-F **blocked** (authorization required by the brief, not given) |
| Director validation | **pending** (`docs/milestones/BRIEF_011_VALIDATION.md`) |

## Areas reviewed

| Area | Check | Evidence |
|---|---|---|
| Gesture engine | unchanged; gate; identical gestures in 15 replay scenarios with and without gaze | gate output, `reports/b11_modes.json` |
| Camera pipeline | unchanged; 0 frames dropped in all scenarios | PERFORMANCE_011.md |
| Face and iris observations | features from the unmirrored frame; quality gate with reasons | `test_gaze_estimation.py` |
| Head-pose estimation | yaw/pitch from the transformation matrix, roll from the corner line; used in the ray | GAZE_ENGINE.md, synthetic tests |
| Gaze feature extraction | offsets, openness, gate thresholds; serialization for recordings | `test_gaze_estimation.py`, `test_gaze_recording_tools.py` |
| Calibration | outlier removal, minimum dots, refusal with reasons, storage, validity on screen/camera change | `test_gaze_workflow.py` |
| Accuracy evaluation | separate points, Short grid avoiding calibration points, metrics, each face result counted once | `test_gaze_workflow.py`, `test_gaze_estimation.py` |
| Screen-coordinate mapping | logical pixels, screen origin, scaling | `test_gaze_estimation.py` |
| Video-coordinate mapping | inside / outside / invalid; frame rectangle | `test_gaze_estimation.py`, screenshot 12 |
| Live gaze marker | hidden without estimate, uncertainty disc | screenshots 06, 13 |
| Gaze trail | segments break at gaps; draws (pixel test after a defect) | `test_gaze_heatmap.py` |
| Heatmap accumulation | time weighting, frame-rate independence, invalid observations ignored | `test_gaze_heatmap.py`, HEATMAP_BENCHMARK_011.md |
| Heatmap reset behavior | verified Short change, manual reset, mode change, recent decay | `test_gaze_heatmap.py`, `benchmark_heatmap.py` |
| Video identity tracking | salted hash of the preview tab's video id, memory only | controller code review, endurance (29 Short changes) |
| Invalid observations | no face, closed eyes, turned head, out-of-range estimate, stale | `test_gaze_estimation.py` |
| Gaze privacy | memory only; calibration aggregates only; no gaze in diagnostics export | `test_the_standard_diagnostics_export_contains_no_gaze_data`, PRIVACY_AND_SECURITY.md |
| Multiplayer gaze messages | schema, range, consistency, rate, age, context | `test_coop_gaze.py` (16) |
| Guest viewing-region mapping | selector overlay, mapping into the rectangle | code review, screenshot 20 (two computers untested) |
| Remote observation timing | 1 s staleness, 1.5 s grace after a Short change, never extrapolated | `test_coop_gaze.py`, endurance |
| Sharing consent | both switches; eye tracking alone shares nothing; stopping removes the friend at once | `test_coop_gaze.py` |
| Transport security | VPN range or loopback only; plain LAN refused with a reason | `test_unencrypted_network_keeps_sharing_off`, screenshot 21 |
| Co-op permissions | gaze never reaches the dispatcher; guest actions unchanged | `test_gaze_cannot_trigger_actions_and_is_rate_limited`, existing Co-op tests |
| Live Shorts preview | gaze layer clipped to the Short; layer failure keeps the Short drawing | `test_a_gaze_error_switches_gaze_off_and_nothing_else` |
| Studio / Broadcast / Background | gaze drawn in Studio; Broadcast hides the Short (layer not drawn, engine cost only); replay in all modes | PERFORMANCE_011.md |
| Unified Settings | Eye tracking page sections; saved gaze view starts the face worker at launch (defect fixed) | `test_a_saved_gaze_view_starts_the_face_worker_at_launch` |
| Themes | settings in Black, White, Gray; 19 switches during endurance without stalls | screenshots 14, endurance |
| Diagnostics | gaze lines incl. friend's accepted / dropped positions | `test_diagnostics_show_the_friends_accepted_and_dropped_positions` |
| Existing analytics | unchanged; no gaze positions stored | code review |
| Clown, Transparent Background, Wrapped | unchanged; run with gaze in replay and endurance | PERFORMANCE_011.md |
| Performance and memory | gaze +0.25-0.6 CPU points; 20 min +0.05 MB/min; all structures bounded | PERFORMANCE_011.md |
| Endurance workflow | resumable queue: completed skipped, interrupted marked, memory check with safe stop, stop file | `endurance_011.ps1` exercised (status, low-memory stop, interrupted, stop file) |
| Windows packaging | 0.11.0b1 build, self-test PASS | WINDOWS_DISTRIBUTION.md |
| Installer | install, shortcuts, Apps entry, upgrade, uninstall via the Apps command, remove-data option, in an isolated location | WINDOWS_DISTRIBUTION.md |
| Shutdown and cleanup | sessions end, friend cleared, camera stops; test browsers keep temp files in their profile | tests, `browser_helpers.py` |

## Defects found and fixed

| Defect | Severity | Fix / test |
|---|---|---|
| The gaze trail drew nothing (unsupported `QPen` keyword; error swallowed by the layer's safety net) | High (feature) | pens set explicitly; pixel test; drawing errors now shown in Diagnostics |
| A saved gaze view or sharing did not start the face worker at launch | High (feature after restart) | decided again after the gaze controller exists; regression test (fails without the fix) |
| Calibration result box could not be closed with Esc or its close button | Medium (usability) | escape button; test |
| Heatmap blocky and tinting the whole Short | Medium (visual) | 27 x 48 grid, low densities transparent |
| Test browsers left 30-75 MB packages in `%TEMP%` per run (filled drive C:) | Medium (environment) | browser TEMP inside the throw-away profile, verified; the 4.1 GB of leftovers deleted with the Director's approval |
| Installer upgrade forgot an earlier desktop shortcut | Low | earlier shortcuts kept and recorded; retested |
| Uninstaller left its temporary copy in `%TEMP%` | Low | the copy removes itself; retested |
| Per-cell heat colouring (0.65 ms per rebuild) | Low (performance) | vectorized (0.08 ms), parity-tested |
| Benchmark crashes on empty metrics; Short grid coinciding with calibration points; clock mismatch layer vs remote | Low (tooling / correctness) | fixed during development with tests |

## Rejected after experimentation

Affine / quadratic / head-term regressions, per-eye models, region classifier, 5-dot
calibration, strict eye agreement, One Euro, Kalman, separate head smoothing
(GAZE_BENCHMARK_011.md); `--disable-component-update` for test browsers (did not stop the
downloads).

## Development failures

* Drive C: reached 0 MB during the run (test-browser leftovers); work continued with
  temporary files on E: until the Director approved the deletion.
* A smoke run of the endurance script failed on a keyword clash (`name`) and one wrote an
  outdated report; caught before the 20-minute run.
* Shell heredocs turned `\b` and `\n` escapes into control characters in two edits (a
  PowerShell path); caught by inspection and fixed before commit.

## Open risks

| Severity | Risk |
|---|---|
| High (verification) | Human gaze accuracy unmeasured; the point may be too inaccurate to be useful for some people (glasses, light) |
| Medium | Two-computer gaze sharing, the screen-sharing delay and the guest viewing region untested |
| Medium | Real-camera endurance B-F not run (authorization); gaze on a real face over a long session unmeasured |
| Medium | Half-closed eyes and low light weak in simulation |
| Low | Chrome manual only; unsigned build; clean-machine install untested |
| Low (test environment) | Real-YouTube test: automated Edge brings its own tab to the front more often than in Brief 010 (3/21 vs 0/20); a comparison with the previous test helper was inconclusive (that setup failed earlier, at extension start-up) |
| Low (unchanged) | No independent gesture data; false positives and 15 fps wrong-direction events unchanged |
