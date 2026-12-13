# Integration Audit 019 (Computer Vision Foundation & Pre-Data Engineering - Brief 016A)

Date: 2026-12-13. Scope: the whole application at 0.16.0a1 (commits `0910c5e`…HEAD on top of
0.15.2b1 `9bb8c47`).

| Verdict | |
|---|---|
| Technical verification | Full suite on the final code (see `BRIEF_016A_VALIDATION.md` for the exact run): **0 failed**. The only skips are the physical-webcam tests (5, deliberately not run: see below) and the opt-in real-YouTube test (1). The suite includes the Edge browser tests. Regression gate: **no regression in all five configurations**. Lint and formatting clean. |
| Recognition | **unchanged**. No file under `gestures/`, `motion/`, `gaze/` or `vision/` changed (`git diff 9bb8c47..HEAD`). `core/pipeline.py` and `core/auxiliary.py` were refactored onto the shared hand stage and the consumer model, and the gate is identical. `config/settings.py` gained three appearance fields only. |
| New recognizers | research only: phase lifecycle (rejected), circle (not ready), Double Fist (promising, unvalidated). None is reachable from Live Control. |
| Product | RGB hand feedback (approved) is complete and tested. Watch Studio is unchanged; the hosting probe is a script. |
| Data protection | no protected recording opened; the lab and the session adapter refuse holdouts (tested); no image, video, audio or personal data committed |
| Director validation | pending (`BRIEF_016A_VALIDATION.md`) |

## Areas reviewed

| Area | Result | Evidence |
|---|---|---|
| Engine composition | the window builds `ComputerVisionEngine`; compatibility attributes kept; shutdown stops every module | `test_cve_engine.py`, full suite |
| Module independence | a failing optional module does not stop hand processing; modules run only with a consumer | `test_cve_engine.py` |
| Layering | `cve` imports no UI, Qt, MediaPipe, actions, integrations, storage or services | `test_architecture.py` |
| Live = replay | one per-frame hand path; settings and downscale reach both | `test_cve_hand_stage.py` |
| Frame truth | exact repeats are flagged and still processed; reused buffers are never counted as repeats | `test_camera_truth.py`, `tests/integration/test_pipeline.py` |
| Diagnostics | measured module status and frame truth; "-" when not measured | `test_cve_engine.py`, `test_ui_copy_diagnostics_property_call.py`, `test_tracking_tab_details_refresh.py` |
| RGB feedback | success-only, drop-not-queue cooldown, strobe limit, Test Mode, modes, migration, overlay pixels, settings UI | `test_hand_feedback.py`, `test_hand_feedback_ui.py` |
| Research lab | frozen rules reproduce the benchmark exactly; causal features; grouped CV; holdout refusal | `test_research_lifecycle_lab.py`, `test_research_ml.py`, `test_research_sessions.py` |
| Data collection compatibility | all 16 D016 labels mapped; synthetic P00 pilot recorded, verified, replayed | `test_research_sessions.py`, guide §13 |
| Performance | legacy vs unified: no measurable difference; combined workload (replay camera) at 30 fps | `CVE_ARCHITECTURE_016.md` §6, `reports/b16a/combined_replay.json` |
| Version | 0.16.0a1, shown as "alpha" | `test_release_stage.py` |

## Defects found and fixed

| Defect | Since | Found by | Fix |
|---|---|---|---|
| "Copy diagnostics" raised `TypeError` and copied nothing | Brief 015 | architecture audit | property access; regression test |
| Camera and eye details in Diagnostics → Tracking never refreshed | `6649c7d` (three-tab console) | the combined benchmark could not find a "Camera" tab | refresh on the Tracking tab; regression test (fails on the old code) |
| Hiding the Broadcast overlay switched segmentation off under a Studio background-removed share (share frames stopped; fail-safe, no raw frame) | Brief 015.2 | architecture audit | per-consumer demand; regression test |
| Replay ran a second copy of the per-frame steps and could not take the app's motion settings | Brief 015 | architecture audit | shared `HandStage`; tests |
| The UI said "beta" for every version | always | version bump | stage derived from the version; test |

Errors of my own, caught before they reached a result:
* a boosted-trees output flag (one class predicted);
* a hand identity swap in the tracker lab (p95 ≈ 270 px);
* the migration document claimed a replay-settings test that did not exist (now written);
* a table row that mixed figures from two report files (every figure was re-checked against
  the reports).

## Not verified here

* **The physical webcam.** The Director was not present, and the brief forbids capturing them or
  their surroundings silently, so the hardware tests and any unique-fps measurement were not
  run. The 15 unique fps finding (Brief 015.2) is therefore neither confirmed nor refuted
  (`CAMERA_PERFORMANCE_016.md`).
* Real YouTube (opt-in live test): not run; nothing in the browser path changed.
* The packaged build: see `BRIEF_016A_VALIDATION.md`.
* Two computers, voice, chat: unchanged since 015.2 and not re-tested.
* Human judgement of the RGB feedback.

## Open risks

1. The gaze engine runs on the UI thread (measured harmless so far).
2. C: has 5.7 GB free. Pytest temporary files must go to E:
   (`--basetemp=build\pytest_tmp`), and browser profiles still go to %TEMP% on C:.
3. The development landmark recordings are one person, and their weak labels contain
   artifacts. Every 016A real-data number is comparative, not an accuracy claim.
