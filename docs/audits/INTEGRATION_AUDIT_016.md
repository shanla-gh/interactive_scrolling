# Integration Audit 016 (Motion Engine 4.0 investigation, encrypted session, WebView2 Shared Feed - Brief 014)

Date: 2026-11-30. Scope: the whole application at 0.14.0b1.

| Verdict | |
|---|---|
| Technical verification | Before the last fix: 989 passed / 6 skipped twice, then **1 failure in run 3** (`test_only_one_guest_can_join`: a real race, fixed with two regression tests). Final code, three runs: **991 passed, 0 failed, 6 skipped** each (exit 0, codes written directly). Hardware (real webcam) 5/5. Real YouTube 10/10. Gate: no regression ×5. Packaged self-test PASS. Lint and formatting clean |
| Motion | **Targets not met**, on development data and on the independent H013-01 (34/53, 6 wrong, decision p95 0.59 s). Recognition unchanged from 0.13 (no experiment adopted). True duplicates 0 |
| Session security | the whole Co-op session runs over TLS 1.3, bound to the invitation code; downgrade refused; automated checks only |
| Shared Feed | WebView2 player works (frozen build too); sync measured with a simulated Host; **app identity (RMF Referer) missing**; policy III.E/G/I still read only as a summary |
| Gaze | no new data; Brief 013 result reproduced; look-away candidate found, not adopted |
| Voice / Dual Feed / effects | deferred (documented) |
| Director validation | pending (`docs/milestones/BRIEF_014_VALIDATION.md`) |

## Areas reviewed

| Area | Result | Evidence |
|---|---|---|
| New recording ingestion | 2 development sessions + 1 independent, inventoried (frames, fps, timing, labels, hand coverage); landmarks only | `reports/b14/recording_inventory.json` |
| Dataset separation | H013-01 manifest only until a frozen commit; one-shot guarded run | MOTION_INDEPENDENT_EVALUATION_014 |
| Motion baseline / alternatives / finger / whole-hand / fusion | four profiles, eleven experiments | MOTION_EXPERIMENTS_014 |
| Fast flicks | flick up 3/5 (1 wrong), down 5/5 independent; Down decisions wait for finger recovery | MOTION_FAILURE_ANALYSIS_014 §6 |
| Return suppression / deliberate reversals / repeated scrolling | phase lock after a missed first stroke; reversals 3/4 independent; rhythmic up 1/6 independent | same |
| Tracking dropout | hand present in 55–100 % of the frames of failing segments | same |
| Duplicates | 0 true duplicates (time-aligned) | MOTION_BENCHMARK_014 |
| Ordinary activity | 8 / 150 s development, 0 / 75 s independent (recognitions) | same |
| Calibration | personal profile no better than default on new data (71 vs 71) | same |
| Decision latency | p95 0.528 s (development), 0.59 s (independent); source: flick recovery on downward strokes | same |
| Open palm / half-heart / emergency disable / mappings | stop 6/6 and 3/3; half-heart 1/8 default, 7/8 with the Director's calibration; code unchanged | tests |
| All historical motion configurations | gate: no regression ×5 (after pinning its recordings) | `reports/b14/gate_frozen.log` |
| Gaze accuracy / look-away / Normal Mode / public flag | reproduced 112 px; margin sweep; tests pass; flag in self-test | GAZE_BENCHMARK_014, GAZE_LOOK_AWAY_ANALYSIS_014 |
| Shared Feed / playback requirements / WebView2 vs WebEngine | measured; RMF identity gap and one-autoplay rule documented | SHARED_FEED, WEBVIEW2_VS_WEBENGINE |
| Session encryption / peer authentication | protocol 2; relay and downgrade tests; 200/200 connects | MEDIA_SECURITY |
| Webcam media / consent revocation | unchanged code path; TLS tests pass | test_studio_media |
| Themes / Unified Settings / Broadcast / Background / Wrapped | existing tests pass | full suite |
| Resource usage | no dropped frames in three combined scenarios; Studio media 23.9 fps over the encrypted session; stalls only at start-up and shutdown | PERFORMANCE_014 |
| Installer / shutdown | 164.6 MB zip; self-test PASS; frozen player plays; unsigned; no clean machine | WINDOWS_DISTRIBUTION |

## Defects found and fixed

| Defect | Found by | Fix |
|---|---|---|
| A Host refusing a third Guest could close before the Guest read the certificate → `AttributeError` instead of the refusal message | full-suite run 3 | closed-socket handling + 2 regression tests |
| TLS 1.3 session tickets stalled 3 of 40 encrypted connects on Windows | an intermittent co-op test failure, reproduced by a stress loop | tickets disabled (both channels); 200/200 |
| Gesture gate compared new recordings against old baselines (false regression) | the gate failed after the new sessions arrived | explicit recording list |
| Prompt-count scoring misread extra repetitions as duplicates | event timelines | time-aligned scoring added |
| Matching events at emission time misattributed delayed Down decisions | aligned-score debugging | match at qualification time |
| Shared Feed left a steady 1.15 s offset | sync measurement | tolerance 0.6 s with a 2 s seek hold-off |
| The X1 option allowed open-palm movement right after a stop hold (Play/Pause release) | review | a 1 s stop-release guard |

## Intermittent failures (reported even though reruns pass)

* Co-op TLS connect stall (above): fixed, with a regression test (25 sequential joins).
* `test_only_one_guest_can_join` failed once in 3 runs (race above): fixed; 5 consecutive co-op runs and 3 full runs pass since.
* The Brief 013 single 507 ms UI stall: see PERFORMANCE_014.

## Open risks

1. Motion engine below targets; independent sample small (53 gestures).
2. Shared Feed: no registered application identity in the Referer; developer policies III.E/G/I
   not read verbatim; ads during sync unobserved.
3. No two-computer test of anything networked.
4. pywebview / pythonnet are new runtime dependencies (in the package, verified by the frozen
   player test).
5. C: drive space (checked before builds).
