# Research evaluation protocol (Brief 016A, M158)

The automatic research lab. It complements `DATASET_PROTOCOL_016.md` (roles, holdout rules,
analysis plan), which stays authoritative for data handling.

## 1. Tools

| Script | Answers |
|---|---|
| `scripts/cve_lab.py` | candidates on identical frames: segment scores (benchmark rules), movement scores, degradations, synthetic scenarios, D016 sessions (`--session`) |
| `scripts/lab_timeline_016.py` | the failure timeline of one prompted segment (fingertip, movement labels, each candidate's events by outcome) |
| `scripts/ml_lab_016.py` | causal features, small models, leave-one-recording-out validation |
| `scripts/circle_lab_016.py`, `scripts/hand_state_lab_016.py` | the new-gesture candidates: synthetic sensitivity, arbitration with production, real specificity |
| `scripts/tracker_lab_016.py` | trackers on a known-motion sequence |
| `scripts/bench_cve_016.py` | the real pipeline, any source tree (legacy vs unified) |

## 2. Traceability

Every JSON report records: code revision and whether the tree was dirty; dataset files with
SHA-256; the candidate names and parameters (`phase_lifecycle:first_prior=4`); the evaluation
rules and their version (`MATCH_RULES`, the benchmark rules' origin); synthetic assumptions;
Python, package versions and platform. Model files carry their feature list and training
manifest.

## 3. Candidates

A candidate is any object with `update(tracking) -> list[LabEvent]` and `reset()`. It receives
one `TrackingResult` at a time, **in order**, and may use only what it has seen: real-time
correctness is structural (there is no API to look ahead). Production runs through
`ProductionCandidate` (the real `MotionAnalyzer` + `GestureEngine`), its decision time being
the frame that confirmed the gesture. Adding a candidate is one entry in `CANDIDATES`.

## 4. Scoring rules (frozen: `MATCH_RULES` version 1)

* **Segment level** (Brief 006 benchmark rules, reproduced exactly: production 65 / 81, 1 wrong,
  6 extra, 11 negative events on the frozen four recordings): expected, correct, wrong, extra
  per prompted segment and per direction row; events during negative segments.
* **Movement level**: weak movement labels split each single-direction segment into strokes
  and returns (`research/strokes.py`; turning points with a 0.5-palm band, 10–90 % trimming).
  A directional event belongs to the latest movement in its direction whose span contains it
  (up to 0.7 s late). Outcomes: **correct** (first event of a stroke), **duplicate**, **misread
  return** (the phase lock), **false** (nothing owns it). Longest phase-lock run: consecutive
  missed strokes whose returns were misread.
* **Latency**: decision time minus movement onset, p50 / p95 / p99 with the sample count
  (`latency_n`). With fewer than about 100 latencies, p99 is close to the maximum: read it as
  such.
* **Cost**: candidate milliseconds per frame on this computer.

Changing a rule means a new `MATCH_RULES` version; results of different versions are not
compared.

## 5. Degradations (never interpolation)

`recorded`, `fps20`, `fps15` (frames dropped evenly), `drop10` (10 % random loss), `jitter`
(timestamp noise), `dup15` (every other frame an exact copy: a padding camera). Dropping or
repeating observed frames only; no frame is ever synthesised between two observations.

## 6. Protected data

`guard()` refuses any path under `holdout`, any file named like one, and any recording listed
with the holdout role in a `dataset.json` beside it; `research.sessions.load_session` refuses
holdout sessions through `research.dataset.holdout_of`. Tests cover both. H013-01 is spent and
is never an evaluation set again. Validation-role data: aggregate results only.

## 7. Weak labels: known artifacts

Seen in the failure timelines: a tracking gap can be counted as a movement, and small
wiggles during a return can split it. Movement-level numbers on development data are
therefore comparative (candidate vs production on the same labels), not absolute.
Annotations (016B) replace weak labels; the D016 adapter already maps each prompt label to its
task (`research/sessions.TASKS`), and `ambiguous` prompts are excluded from every score.

## 8. Order of a 016B evaluation

1. `research_dataset_015.py verify` on every session; pilot unique fps ≥ 25.
2. Annotate development sessions; run `cve_lab.py --session ...` for production (the
   baseline) and the candidates; timelines for every misread.
3. Freeze one candidate (commit + configuration hash) on development + validation aggregates.
4. Open the holdout once, for that candidate only.
