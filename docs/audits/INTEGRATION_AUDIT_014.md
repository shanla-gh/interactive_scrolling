# Integration Audit 014 (Gaze Engine 2.0, Doomscroll Studio foundation, playback control - Brief 012)

Date: 2026-11-29. Scope: the whole application after Gaze Engine 2.0 and Calibration 2.0, the
open-palm Play / Pause rework (extension 0.6.0, protocol 4), the Doomscroll Studio workspace
with webcam media, the sliding theme toggle and the Watch Studio / Dual Feed rules.

| Verdict | |
|---|---|
| Technical verification | **passed**. Full suite three times: 946 passed, 0 failed, 6 skipped in each run (exit 0, exit codes written directly; 24 browser fixture tests included). Hardware (real webcam) 5 / 5. Real YouTube 12 / 12 after the occlusion fix (8 / 10 before it). Gate: no regression in all five configurations. Packaged 0.12.0b1 self-test PASS (empty data folder). Lint and formatting clean |
| Gaze | Engine 2.0 measured on the Director's recordings: −19 / −34 / −45 % fixation error; **vertical-third and ninth targets not met**; human validation of the live app pending |
| Open palm | implemented and verified (fixture, real YouTube, unit and Co-op tests); recall for the Director's hand after the change unmeasured |
| Doomscroll Studio | workspace and webcam media verified on one computer (loopback, two processes); **two computers untested**; Shared Feed **blocked** |
| Long sessions | B–F **blocked** (not authorized) |
| Director validation | **pending** (`docs/milestones/BRIEF_012_VALIDATION.md`) |

## Areas reviewed

| Area | Check | Evidence |
|---|---|---|
| Real gaze data processing | session-level splits, untouched final session, no adjacent-frame splits | `gaze_research_012.py`, GAZE_BENCHMARK_012 |
| Gaze Engine 2.0 | per-axis model, eye details only when present, round trip | `test_gaze_engine2.py` |
| Calibration | 13 shuffled dots, lead-in, nothing recorded during the lead-in, refusal below 10 of 13 dots, feedback categories | `test_gaze_workflow.py`, `test_gaze_engine2.py` |
| Accuracy evaluation | separate points, per-axis errors, bias, thirds, jitter, drift, map | `test_gaze_engine2.py::test_accuracy_map…`, screenshot 12 |
| Gaze filtering | One Euro adds no delay to a jump | `test_engine_filter_adds_no_delay_to_a_jump`, GAZE_BENCHMARK_012 |
| Tracking quality | calibrated-range check, blink hold-off, viewing-position hint (never adapts) | `test_gaze_engine2.py` |
| Screen / video mapping | unchanged code; the preview widget moves into Studio and mapping uses its live geometry | B011 mapping tests, Studio test |
| Live gaze marker / trajectory | trail never continues onto another Short (defect fixed, both modes) | `test_a_trail_never_continues_onto_another_short` |
| Heatmap | blur from the measured video-relative error (real error ≈ 0.2–0.36 of the Short gives a wide blur, honestly) | B011 heatmap tests |
| Open-palm Play / Pause | 15 required cases | PLAYBACK_CONTROL.md table |
| Gesture rearming | hold → one event; release → second; dropout < 1 s → no second | `test_gesture_engine.py` (4 new) |
| Emergency disable | separate from the palm; blocks it | `test_playback_toggle.py` |
| Motion engine | swipe recognition unchanged; open-palm drift 0.25 → 0.35 palms | gate (5 configurations, ordinary-activity events 11 → 11) |
| Browser action verification | protocol 4 `expect_paused`, play / pause counter ordering, advertisement refusal | browser fixture tests (3 new), real YouTube |
| Existing Lite Co-op | unchanged protocol; tests pass | `test_coop*.py` |
| Doomscroll Studio UI | layout, moving widgets, one header, collapse, hide remote, close restores | `test_studio_workspace.py` |
| Webcam media | signing, ordering, size limits, share modes, bounded queue, rate limit, both directions, withdrawal, session end | `test_studio_media.py`, `benchmark_studio_media.py` |
| Media permissions and transport security | VPN or loopback only; only the approved guest's address; key derived from the session key | `test_plain_local_network_is_refused_for_webcam_media` |
| Shared Feed | blocked after reading the official terms | DOOMSCROLL_STUDIO.md |
| Multiplayer gaze | Lite gaze unchanged; shown in the Studio centre | `test_coop_gaze.py`, screenshot 23 |
| Sliding theme toggle | order, click, drag, keyboard, no emit on `set_value`, thumb drawn per theme | `test_sliding_toggle.py`, screenshots 24–26 |
| Three themes / Unified Settings | theme switching unchanged; Settings uses the same toggle | `test_normal_mode_ui.py` |
| Diagnostics | gaze viewing-position line; Studio strip | code review, screenshot 28 |
| Broadcast / Background / clown / transparent background / Wrapped | unchanged; in the mode benchmark | PERFORMANCE_012 |
| Resource usage | mode benchmark incl. Studio media; scripts clean their temp folders | PERFORMANCE_012 |
| Windows packaging | 0.12.0b1 build, self-test PASS | `reports/b12/selftest.txt` |
| Shutdown | Studio media stops on close; session end clears the remote picture | `test_studio_media.py` |

## Defects found and fixed

| Defect | Severity | Fix / test |
|---|---|---|
| Vertical gaze from the lid-relative offset (no signal) | High (product) | Engine 2.0 |
| Calibration's first dot competed with the instruction line | High (product) | lead-in, corner counter |
| Second open palm (resume) not recognized for small drift | High (product, Director's complaint) | 0.35-palm tolerance; test failed before |
| A palm held through a short tracking loss toggled twice | High | rearm across dropouts; test failed before |
| A delayed / duplicate toggle could undo the previous one | Medium | protocol 4 `expect_paused`; fixture test |
| The app's cached playback state lagged right after a toggle | Medium (found by the fixture test) | play / pause counter ordering |
| Gaze trail continued onto the next Short (recent mode) | Medium | always cleared; test failed before |
| The normal top bar duplicated the Studio header | Low (visual, screenshot review) | hidden while Studio is open |
| Accuracy map printed "None" for missing values | Low | fixed |
| Real-YouTube test page marked hidden (off-screen browser, Chromium occlusion) | Low (test environment) | flag in the live test; 12 / 12 |
| 219 temporary folders (372 MB) left by scripts | Low (environment) | scripts remove them at exit; existing ones not deleted (approval) |

## Rejected after experimentation

- Brief 011 physical ray, affine / head-position regressions, the radial-basis mapping, the nearest-dot region model, learned head terms, automatic dot rejection.
- The blink-onset detector, the Kalman, median and EMA filters, and the confirmed One Euro filter.
- A pretrained appearance model (no eye images in the data; licences).
- WebRTC, GStreamer and Qt Multimedia for this first media step.
- Retransmitting a Short (platform terms).

## Open risks

| Severity | Risk |
|---|---|
| High | Vertical gaze accuracy (thirds 17–42 %) is not useful for fine heatmaps; needs protocol-2 recordings and a second gaze run |
| High (verification) | Two-computer Studio media and gaze sharing untested; the Director's acceptance of Studio and the toggle pending |
| Medium | Shared Feed blocked; the guest depends on external screen sharing |
| Medium | Long runs B–F not authorized |
| Medium | Media frames authenticated but not encrypted by the app (VPN required) |
| Low | Open-palm recall for the Director after the change unmeasured; old gesture recordings still classify the hand as other / fist during the palm |
| Low | Chrome manual only; unsigned build; clean-machine install untested |
