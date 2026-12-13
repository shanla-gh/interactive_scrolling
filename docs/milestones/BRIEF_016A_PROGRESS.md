# Brief 016A progress and continuation

Persistent tracker for Brief 016A (Computer Vision Foundation & Pre-Data Engineering). If a run
is interrupted, continue from **Exact next action** below. Nothing in this brief needs new
Director data; nothing may touch the protected recordings (`recordings/holdout/`, any
`holdout` role in a research `dataset.json`).

## Starting state (verified 2026-12-13)

| Item | Value |
|---|---|
| Branch / HEAD | `main` at `9bb8c47` (Brief 015.2 delivery) |
| Remote | `origin/main` = `9bb8c47`: the Director pushed Brief 015.2; 0 unpushed commits at start |
| Working tree | clean |
| Version | 0.15.2b1 |
| Python env | `.venv` 3.12: mediapipe 1.2.3, numpy 2.2.6, opencv-contrib 4.12 (includes `cv2.ml`), PySide6 6.10.3; **no scikit-learn, no scipy** |
| Disks | E: 806 GB free; **C: 5.7 GB free (99 % full)**: heavy output goes to E: only |
| Data available | landmark recordings (JSON) only: 4 frozen dev sessions (gate), s13 right/left (dev), H013-01 (**spent**, not reused), 4 gaze sessions. **No raw-video research recording exists** (the app's research folder is empty). |

## Dependency-aware plan

| # | Work | Depends on | Status |
|---|---|---|---|
| 1 | M152 baseline: suite + gate on the starting commit | - | COMPLETED |
| 2 | M153.1 architecture audit (`CVE_ARCHITECTURE_016.md` §2) | - | COMPLETED (doc pending) |
| 3 | M154 frame truth: unique-frame detector, frame-rate monitor | 2 | COMPLETED |
| 4 | M153 CVE package: shared hand stage (live = replay), engine composition, module status | 2, 3 | COMPLETED |
| 5 | Gate x5 + full suite after the architecture change | 4 | COMPLETED (1105 passed; gate clean) |
| 6 | M156 lifecycle: synthetic trajectories, production phase-lock reproduction, candidate lifecycle | - | COMPLETED (candidate rejected on real data) |
| 7 | M157 temporal ML: causal features, grouped validation, baselines | 6 (movements) | COMPLETED |
| 8 | M158 lab: experiment runner, frozen evaluation rules, manifests, visualizations | 6, 7 | COMPLETED (failure timelines; p99 latency) |
| 9 | M155 tracker comparison interface and preliminary measurements | 4 | COMPLETED (`TRACKER_COMPARISON_016.md`) |
| 10 | M159 circle candidate; M160 hand state + double fist candidate | 6 | COMPLETED (circle not ready; Double Fist v2 promising) |
| 11 | M161 gaze research preparation | 4 | COMPLETED (`GAZE_RESEARCH_016.md`) |
| 12 | M162 RGB hand visual feedback (product) | - | COMPLETED (`RGB_VISUAL_FEEDBACK_016.md`) |
| 13 | M163 Watch Studio integration study, UI follow-up, CVE presentation | 4, 12 | COMPLETED (hosting probe; Tracking-tab defect fixed) |
| 14 | M164 data collection guide compatibility | 3, 8, 10 | COMPLETED (session adapter; unique-fps acceptance; D016-05 Essential) |
| 15 | M165 regression, performance, combined workload; Audit 019; report | all | IN_PROGRESS (gate x5 clean; suites; camera measurement, package, report pending) |

## Completed work

* Baseline on `9bb8c47`: suite 1081 passed / 3 failed / 6 skipped - the 3 failures are the
  recorder's correct 5 GB free-space refusal (pytest temp on C:, 5.7 GB free). With
  `--basetemp=build\pytest_tmp` (E:) they pass. Gate: no regression x5. Evidence:
  `reports/b16a/baseline_suite.txt`, `baseline_gate.txt`.
* Defect fixed: "Copy diagnostics" always raised TypeError (property called). Regression test.
* Defect fixed: hiding the Broadcast overlay switched segmentation off under a Studio
  background-removed share (frames silently stopped). CVE consumers; regression test.
* CVE package (`src/interactive_scrolling/cve/`): `camera_truth` (exact-repeat detector, frame
  truth monitor; per-frame `repeat` flag in ProcessedFrame and research sidecars), `hand_stage`
  (one per-frame code path for live pipeline and replay), `engine` (composition, consumers,
  module status, shutdown). Architecture test forbids cve -> actions/integrations/storage/ui.
* Research lab: `research/synthetic_hand.py` (moved from tests), `trajectories.py` (21
  scenarios with assumptions), `lifecycle.py` (PhaseLifecycle candidate), `lab.py` (candidates
  on identical frames, movement-level matching), `strokes.py` (weak movement labels),
  `features.py` + `models.py` (causal features, LR / RF / boosting, grouped CV);
  `scripts/cve_lab.py`, `scripts/ml_lab_016.py`.
* Full suite after CVE: 1105 passed, 0 failed (`reports/b16a/cp1_suite.txt`); gate clean.

## Current experiment

Final verification: full suite on the final code, in-memory camera measurement
(`scripts/camera_truth_016.py`, nothing stored), packaged build and self-test, then
`BRIEF_016A_VALIDATION.md` and `BRIEF_016A_REPORT.md`.

## Latest verified commit

`4d879c2` (recordings report unique fps). Pushed: no (see the report for the push attempt).

## Exact next action

If interrupted: run the full suite with `--basetemp=build\pytest_tmp_final`, then the camera
script, then `scripts/build.ps1` (PowerShell) and the self-test; write the validation and report documents
from `reports/b16a/` (every figure there has been checked against its report file).
