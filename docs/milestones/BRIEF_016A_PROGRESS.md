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
| 8 | M158 lab: experiment runner, frozen evaluation rules, manifests, visualizations | 6, 7 | IN_PROGRESS (runner done; visualization pending) |
| 9 | M155 tracker comparison interface and preliminary measurements | 4 | NOT_STARTED |
| 10 | M159 circle candidate; M160 hand state + double fist candidate | 6 | NOT_STARTED |
| 11 | M161 gaze research preparation | 4 | NOT_STARTED |
| 12 | M162 RGB hand visual feedback (product) | - | NOT_STARTED |
| 13 | M163 Watch Studio integration study, UI follow-up, CVE status presentation | 4, 12 | NOT_STARTED |
| 14 | M164 data collection guide compatibility | 3, 8, 10 | NOT_STARTED |
| 15 | M165 regression, performance, combined workload; Audit 019; report | all | NOT_STARTED |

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

None running. Next: commit, then M159 circle / M160 hand state.

## Latest verified commit

`9bb8c47` (work above not yet committed at the time of writing).

## Results

* Synthetic scenarios (movement level): production reproduces the reported phase lock
  deterministically (`missed_first_up`: 6 Down, 0 Up; `dropout_first_stroke`: 5 Down). Totals:
  production 61/86 correct, 22 misread returns, longest lock 6; PhaseLifecycle 79/86, 7, 2.
* Real development recordings (6, weak labels; `reports/b16a/lab_dev_v1.json`,
  `lab_dev_ablation.json`): directional finger rows production 104/140 (22 wrong), candidate
  95/140 (51 wrong). The candidate fixes the canonical right-hand rhythmic-up lock but
  re-phases into the wrong phase on real flicks. Disabling re-phasing does not help (88/140).
* Lab segment scorer reproduces benchmark_motion exactly for production (65/81, 1 wrong, 6
  extra, 11 negatives on the frozen four).
* ML (`reports/b16a/ml_dev*.json`, 447 decision-point examples, leave-one-recording-out):
  speed rule 75.6 %, logistic 78.7 %, forest 79.0 %, boosting 79.9 %; forest with time-scale
  augmentation of training folds 80.8 %. Inference < 30 us.

## Failed experiments

* PhaseLifecycle v1 (pose-independent fingertip lifecycle + engagement + speed-evidence
  re-phasing): better on synthetic, worse on real data. Not promoted.
* First Boosted wrapper predicted one class: wrong OpenCV output flag (fixed:
  `DTREES_PREDICT_SUM`). Not a model result.

## Outstanding problems

* C: is nearly full (5.7 GB); browser tests create profiles in %TEMP% on C:.

## Exact next action

Commit the verified work, then M159 (circle candidate) and M160 (hand state / double fist).
