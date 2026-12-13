# Brief 016A report: Computer Vision Foundation & Pre-Data Engineering (0.16.0a1)

Date: 2026-12-13. Integration Audit 019: `docs/audits/INTEGRATION_AUDIT_019.md`.
Director checklist: `docs/milestones/BRIEF_016A_VALIDATION.md`.

**Answer (Section C): yes.** Brief 016B can begin meaningful data-driven experiments as soon as
the *Essential* recordings exist. Every 016A lab reads the D016 session folders directly, and
the production baseline is one command. The guide now accepts takes on real (unique) frame
rate. One condition: D016-05 moved to Essential, because both new-gesture candidates depend on
it.

Ground rules for everything below:

* **No new data, and no protected data.** No recording of a person was made. The webcam was
  not opened (see Section G). H013-01 stayed spent, and no holdout was read: the lab refuses
  them, and tests prove it.
* **Real data** means the six existing development landmark recordings (one person, Briefs
  006–013; 19.6 minutes), scored with **weak labels** from the prompts. Every real-data number is
  **comparative** (candidate vs production on the same frames), not an accuracy claim.
* **Synthetic** means generated hand landmarks or a moved public photograph, never a person.
* **Recognition is unchanged.** No file under `gestures/`, `motion/`, `gaze/` or `vision/`
  changed. The regression gate shows no regression in all five configurations.

---

## Section A: Unified Computer Vision Engine (M153, M154)

Details: `docs/architecture/CVE_ARCHITECTURE_016.md`, `CVE_MIGRATION_016.md`.

| Topic | Before 016A | CVE 1.0 |
|---|---|---|
| **Ownership** | the main window built the pipeline and two auxiliary workers by hand; features switched workers directly | `cve.ComputerVisionEngine` owns camera, hand, motion, face and segmentation, and reports each module's status |
| **Module boundaries** | implicit | layers: shared camera and temporal → hand perception → motion and gestures → optional modules → gaze (passive). The architecture test forbids `cve` from importing UI, Qt, MediaPipe, actions, integrations, storage or services |
| **Shared camera pipeline** | capture thread → latest-value mailbox (2) → processing thread | unchanged (it was correct), plus **frame truth**: every frame is checked for being a bit-exact repeat, and the delivered vs unique rate, intervals and brightness are measured |
| **Timestamps** | host arrival (`perf_counter_ns`) plus the driver sample time when available | unchanged. The tracker receives milliseconds derived from the capture time. Research frames keep `capture_ns`, `sample_ns`, `completed_ns` and now `repeat` |
| **Scheduling** | latest-value (outdated frames skipped and counted); optional workers on frame taps, at most 15/s | unchanged, plus **per-consumer demand**: a module runs while any consumer needs it |
| **Hand perception** | two copies of the per-frame steps (live and replay) that had drifted | one `HandStage` used by both; `HandLandmarkSource` is the tracker interface |
| **Motion intelligence** | `MotionAnalyzer` + `GestureEngine` | identical code |
| **Gaze** | passive; runs on the UI thread from the face worker's latest result | unchanged, and a registered face consumer. The UI-thread placement is recorded as a 016B item |
| **Optional face and head** | toggled by each feature | consumers: clown effect, eye analytics, eye overlay, gaze, eye calibration |
| **Action routing** | gestures reach the Action Router | the engine emits `GestureEvent`s only; permissions, playback and acknowledgements stay in `actions/` (enforced) |
| **Legacy compatibility** | – | `window.pipeline`, `segmenter` and `face_worker` still exist; recording formats gain one optional field |
| **Migration** | – | complete; five verified steps, each its own commit; rollback by revert, with no data migration |
| **Performance** | legacy `9bb8c47` | same input, same script, 30 s each: processed 29.95 vs 30.02 fps, latency p50 31.8 vs 29.4 ms, CPU 5.4 vs 5.2 %, RSS 496 vs 493 MB. **No measurable cost** (single runs; within run-to-run variation) |

**Is CVE 1.0 a genuine architectural improvement or a renaming?** A genuine but **modest**
improvement in ownership and contracts. It is not new perception: the threading core and every
recognizer are the same code, and I would not claim more. What makes it real:

1. **It removed three real defects that came from the missing ownership:**
   - replay ran a drifted copy of the per-frame steps;
   - hiding the Broadcast overlay switched segmentation off under a Studio share;
   - "Copy diagnostics" crashed.
2. **New measurement.** Repeated camera frames were invisible to the app before; now every
   frame carries the fact, and so does every research recording.
3. **Enforced layering**, tested: the engine cannot reach into actions, UI or storage.
4. **One code path for replay and live.** That is what makes the research lab's numbers
   evidence about the live engine.

---

## Section B: Research results

| Class | Items |
|---|---|
| 1. **Implemented functionality** | CVE 1.0, frame truth, RGB hand feedback, the research lab and session adapter, unique-fps acceptance in the recorder |
| 2. **Preliminary research results** | the phase lock reproduced on synthetic data; the phase-lifecycle candidate **rejected** on real data; temporal ML about 80 % on stroke-vs-return decisions (speed rule 76 %); circle false-positive rate about 2 per minute; Double Fist v2 with 0 false events in 19.6 min; motion blur dominating tracker loss |
| 3. **Unvalidated hypotheses** | that the 15 unique fps finding still holds and explains misses; that hand configuration at the turn separates strokes from returns; that per-person return timing is stable; that Double Fist is reliable on real double fists |
| 4. **Needs new Director data** | real sensitivity of Circle and Double Fist (D016-05), every accuracy number, flick vs rhythm strata, gaze accuracy against targets, camera rate under the Director's light |
| 5. **Production-ready behaviour** | CVE 1.0 and RGB hand feedback only. **No recognizer change is production-ready**, and none was made |

**Trackers** (`TRACKER_COMPARISON_016.md`). Compared on a known-motion sequence:
MediaPipe VIDEO mode at 640 / 480 / 320 inference width, and IMAGE mode. Findings:

* Motion blur dominates: every configuration loses the hand in 30–42 % of fast, blurred frames,
  and nothing else drops below 0.95.
* VIDEO mode is about 10 ms per frame faster than IMAGE mode in motion, with a small lag in fast
  strokes (p95 error 3.4 px at 1280 width, about 2 % of the 160 px test stroke).
* Width 320 loses accuracy for no latency gain.
* Rejected for this app: large PyTorch / ONNX hand models (GPU-oriented frameworks).
* Not built: an optical-flow gap filler, because blur defeats flow too.
* Existing weakness: detection under blur, which points at exposure (light) more than at the
  tracker.

**Motion Lifecycle & Recovery** (`MOTION_LIFECYCLE_RESEARCH_016.md`).

* **Phase-lock hypotheses.** After a missed stroke, the return and a deliberate opposite stroke
  are the same 2D signal. Five possible tie-breakers:
  - observing the stroke anyway;
  - kinematic asymmetry;
  - hand configuration at the turn;
  - learned personal timing;
  - interaction feedback.
* **Synthetic.** The production engine reproduces the phase lock deterministically
  (`missed_first_up`: 6 × Down, 0 × Up). Over 21 scenarios:

  | | Correct (of 86) | Misread returns |
  |---|---|---|
  | Production | 61 | 22 |
  | Candidate | 79 | 7 |

* **Historical development data**, directional finger rows:

  | | Correct (of 140) | Wrong |
  |---|---|---|
  | Production | 104 | 22 |
  | Candidate | 95 | 51 |

  The same ordering holds at 15 fps, with 10 % frame loss and with a padding camera.
* **Why the candidate fails** (failure timelines):
  - Real flicks dwell 0.5–0.8 s at the top and return as fast as they went. Both facts
    contradict the synthetic assumptions.
  - On a flick series: production 8 of 9 correct; the candidate 1 of 9, with 6 returns read as
    Down.
  - On the rhythmic series (the canonical lock): production 0 of 11 with 5 misread; the
    candidate 8 of 11 with 3 misread.
  - **The two styles need opposite answers from the same position signal.**
* **Adaptive Intent Lock: not recommended as a mechanism.** It cannot fix a lock that starts
  with a missed *first* stroke, because nothing is confirmed to anchor it. For flicks it would
  need a window of about 1 s, which would block deliberate reversals. Use personal timing as a
  feature of a learned arbiter instead.

**Temporal ML** (`TEMPORAL_ML_RESEARCH_016.md`).

* Setup:
  - 447 decision-point examples, labelled stroke or return at the production decision distance;
  - 18 causal features (a test proves truncation-invariance);
  - leave-one-recording-out validation.
* Balanced accuracy:

  | Method | Balanced accuracy |
  |---|---|
  | Temporal order (production's assumption) | 0.533 |
  | Speed rule | 0.755 |
  | Logistic regression | 0.787 |
  | Random forest | 0.789 |
  | Boosted trees | 0.798 |
  | Random forest + time-scale augmentation | 0.807 |

  Inference takes under 30 µs.
* The relative speed of the two movements carries most of the signal.
* One decision in five is still wrong: **not promotable**, but the right shape of approach for
  annotated data.

**Circular Refresh** (§7).

* Synthetic: v1 found 48 of 48 test circles with 0 synthetic false positives.
* Real false circles over 19.6 min with no circles performed:

  | Version | Fingertip | Palm |
  |---|---|---|
  | v1 | 190 | 93 |
  | Best version | 37 | 29 |

* A real swipe and its return trace a *rounded loop*, and production emitted 32 swipes during
  24 synthetic circle clips.
* Geometry alone cannot separate the two; this needs an interaction decision (Section H).

**Double Fist** (§8).

* Anatomical handedness: the per-frame MediaPipe label disagrees with the hand used in up to
  9.9 % of frames (left-hand session), so a per-frame label would misroute actions. The
  candidate tracks the hand and votes, and **withholds** when unclear.
* Results:
  - v1 (any non-fist release): 28 false events in 19.6 min, during pointing swipes and
    thumbs-up.
  - **v2 (open-hand release): 0 false.**
  - Synthetic: 18 of 18 for both versions.
  - Production emitted nothing on any double-fist clip, so it conflicts with neither Open Palm
    nor scrolling.
* Real sensitivity is unknown.

**Gaze** (`GAZE_RESEARCH_016.md`). Passive only; preparation, no engine change.

* The face module is now demand-driven.
* The D016 gaze prompts map to the `gaze` task.
* 016B questions, in order: accuracy by region; dependence on unique fps and light; blinks;
  only then model changes.

**Failed approaches**, each with its lesson in the documents:

* the phase-lifecycle candidate and two ablations;
* circle geometry tuning;
* Double Fist v1.

Errors of my own that I caught (all recorded in Audit 019):

* a wrong OpenCV output flag;
* a tracker identity swap;
* a documented test that did not exist;
* a table row mixing two report files.

**Promising:**

1. Double Fist v2.
2. A learned stroke/return arbiter with style strata.
3. Exposure as the first-order variable for missed fast strokes.

---

## Section C: Research infrastructure

| Piece | What exists | Evidence |
|---|---|---|
| Experiment runner | `scripts/cve_lab.py`: any candidates on identical frames, parameterised (`phase_lifecycle:first_prior=4`), degradations, synthetic catalogue, D016 sessions | `test_research_lifecycle_lab.py` |
| Model comparison | `scripts/ml_lab_016.py`: majority, two rules, logistic, forest, boosting; balanced accuracy and per-class recall; persistence with feature-list check | `test_research_ml.py` |
| Alternative trackers | `HandLandmarkSource` interface; `scripts/tracker_lab_016.py` | `TRACKER_COMPARISON_016.md` |
| Feature extraction | `research/features.py`: causal decision-point features | truncation test |
| Replay | live and replay share `HandStage`; video replay through the real tracker (`research_analyze_015.py --replay`) | `test_cve_hand_stage.py` |
| Evaluation methodology | frozen `MATCH_RULES` v1 (segment level reproduces the historical benchmark exactly); movement level with correct / duplicate / misread-return / false; latency p50 / p95 / p99 with n | `RESEARCH_EVALUATION_PROTOCOL_016.md` |
| Failure visualization | `scripts/lab_timeline_016.py` | screenshots (local) |
| Frame-rate comparison | `fps20`, `fps15`, `drop10`, `jitter`, `dup15`: dropping or repeating observed frames, **never interpolating** | protocol §5 |
| Dataset protection | `guard()`, `load_session`, `session_prompts` and the event labs refuse holdouts; duplicate session ids and single-group validation refused | `test_research_sessions.py` |
| Reproducibility | every JSON report: code revision, uncommitted-changes flag, dataset SHA-256, parameters, rules version, environment | re-runs reproduced the circle and timeline figures exactly |

**Can Brief 016B immediately begin meaningful data-driven experiments after the Director
supplies the Essential recordings? Yes.**

* `research_dataset_015.py verify` checks each session.
* `cve_lab.py --session D016-01 --session …` gives the production baseline at the movement
  level, plus the candidates.
* `ml_lab_016.py --session …` trains and validates leave-one-session-out.
* `hand_state_lab_016.py --session D016-05` and `circle_lab_016.py --session D016-05` report,
  per prompt, the repetitions asked for, those found, the false events, and production's events
  on the same prompts.

All of it is tested end to end on sessions written by the real recorder. Two caveats:

* the first numbers will be weak-label numbers until the annotation pass (the annotation tool
  exists since Brief 015);
* the Essential set alone would have left the two new gestures untestable. That is fixed by
  moving D016-05 to Essential.

---

## Section D: RGB hand visual feedback (M162)

Details: `docs/architecture/RGB_VISUAL_FEEDBACK_016.md`.

| Topic | Behaviour |
|---|---|
| **Default: Unified RGB** | both hands share one colour, stepping through a six-colour palette |
| **Shared colour behaviour** | one state for every view (Studio video and Broadcast overlay) |
| **Split-hand mode** | each hand steps on its own acknowledgements; the left hand starts half-way through the palette |
| **Static mode** | the "Skeleton style" colour, never changes. A colour chosen before 0.16 is kept: the migration starts those users in Static |
| **Cooldown** | 475 ms by default (450–1500), monotonic clock. Inside it an acknowledgement is **dropped, not queued** |
| **Rapid actions** | a success every 50 ms for 5 s gives at most about 2 changes per second (WCAG 2.3.1 allows at most 3 flashes per second); no delayed changes after the hand stops |
| **Success acknowledgement** | only a final `SUCCEEDED` record from this person's own action changes the colour. Refused, failed, unknown, no-change, unmapped, guest or duplicate records do not |
| **Test Mode** | Gesture Test (recognised, deliberately not executed): the colour stays and the bones turn dashed for the cooldown |
| **Accessibility** | Reduced Motion: no fade; no strobing; colour is never the only signal (outcome banner and history unchanged) |
| **Settings** | Settings > Appearance > Visual effects > Hand colour feedback (Unified Settings, not Diagnostics). Invalid palettes are refused with a message; palette and cooldown are disabled in Static mode |
| **Rendering performance** | 5,000 offscreen paints per case, interleaved. Median: 483 µs static, 483 µs at rest, 493 µs mid-fade. **No measurable overhead** |
| **Verification** | 15 unit and 3 integration tests, including pixels from the real overlay renderer; 48 changes in the combined workload at 30 fps |

Visual evidence (local, not committed; it contains no person):

* `screenshots/brief016a/rgb_hand_feedback_states.png`: synthetic hand, five states;
* `screenshots/brief016a/settings_hand_colour_feedback_crop.png`.

---

## Section E: Product follow-up (M163)

* **Watch Studio integration** (`WATCH_STUDIO.md`, Brief 016A section):
  - Cross-process window re-parenting was rejected (a fragile window hack).
  - In-process WebView2 hosting works in a probe: a controller inside a Qt widget in 1.09 s,
    navigation and resize OK, no new dependency.
  - Recommended as a 016B prototype behind a setting, with the separate window as fallback.
* **Remaining player limitations:**
  - YouTube playback in the hosted controller is untested, as are focus between Qt and the
    page, DPI changes, browser-process failure while hosted, and the frozen build;
  - the application identity is still missing.
* **UI:**
  - the Hand colour feedback section in Settings;
  - the version label says alpha / beta correctly;
  - Diagnostics > Tracking details refresh again (dead since the three-tab console).
* **CVE presentation:** Diagnostics > Tracking lists each module with measured state, rate,
  per-frame cost and result age, plus a frame-truth block with a padding hint. Nothing is
  estimated; unmeasured values show "-".
* **Existing product regression:** full suite, including the Edge browser tests (Section G);
  the combined workload with Diagnostics, effects and RGB changes ran at 30 fps with 0–1 UI
  stalls per phase.

---

## Section F: Director data collection (M164)

The practical guide is `docs/research/DIRECTOR_DATA_COLLECTION_GUIDE_016.md` (§13 lists what
changed).

| Question | Answer |
|---|---|
| Did the 29-recording plan change? | **No recording was added or removed.** One priority changed, and one acceptance rule was fixed |
| Why | **D016-05 → Essential**: it holds the only real circles and double fists, which both 016A candidates need (+3 min). **Acceptance on unique fps**: every card accepted a take on the delivered rate (F ≥ 25), which a camera padding 15 real images to 30 fps passes |
| Essential vs optional | **Essential (63 min)**: D016-00, -01, -02, -03, -05, -N1, -S1; H016-01, -02, -03, -N1, -N2, -S1. **High value (23 min)**: D016-06, -07, -G1, -G2; H016-04, -G1, -G2; V016-01, -02, -03, -N1. **Optional (10 min)**: D016-04, V016-G1, I016-01, -02, -03 |
| Pilot | Session 0 (§4): free space, camera discovery, the 5 s camera benchmark (≥ 25 unique fps, else add light), then the 23 s test recording D016-00 |
| Exact commands | on every card, e.g. `.venv\Scripts\python.exe scripts\research_record_015.py --protocol P05 --id D016-05 --conditions "laptop camera, room light" --consent` |
| Camera configuration | built-in webcam, index 0, Media Foundation, 1280×720 requested at 30 fps (this camera offers no 60) |
| Unique-FPS verification | before: `benchmark_camera_015.py` (§4 step 3). After every take: the script prints `unique U fps`; accept U ≥ 25. Live: Diagnostics > Tracking > Frame truth. A three-method comparison: `scripts\camera_truth_016.py` (stores nothing) |
| iPhone fallback | optional takes I016-01 to -03 (§9), recorded on the phone and imported; with no iPhone, the laptop-only fallback (§12) gives a complete dataset |
| Expected output | per take a folder with `meta.json`, `video_000.avi`, `frames.jsonl`, `events.jsonl`, `manifest.json` (the manifest now includes `unique_fps` and `repeated_frames`) |
| Storage | about 27 GB for the laptop sessions (plus about 9 GB iPhone) on E: only; the tools refuse to start below 5 GB free; C: has 5.7 GB free |
| Integrity | `research_dataset_015.py verify <id>` → `<id>: ok` (SHA-256 of every file in the manifest) |

Verified here: a synthetic P00 pilot was recorded to a scratch folder (640 frames, 0 dropped,
`verify` OK) and read and scored by the lab.

---

## Section G: Quality and delivery

| Item | Result |
|---|---|
| Final version | **0.16.0a1** (alpha; not released, no tag) |
| Local HEAD / commits | see "Delivery state" below |
| Push / CI | see "Delivery state". No CI is claimed: no authenticated CI evidence exists for this run |
| Full test totals | see "Delivery state" (final run on the final code). Earlier runs this brief: 1161, 1167 and 1172 passed, all with 0 failed |
| Historical motion regression | `scripts/gesture_gate.ps1`: **no regression in all five configurations** (recorded, fps20, fps15, drop10, finger only) |
| Real-browser tests | Edge with the extension, inside the full suite: passed |
| Webcam tests | **not run.** The hardware tests and the in-memory camera measurement need the physical webcam; the environment's permission system refused camera access, and it was not retried by any other route. The 5 hardware tests are the suite's skips |
| Real YouTube (opt-in) | not run; nothing in the browser path changed |
| CVE performance | legacy vs unified, same input: no measurable difference (Section A) |
| Combined workload | replay camera + real window and tracker: phases A–D at 30.0–30.1 fps, UI stalls 0, 0, 1, 0; 48 RGB changes and 48 effects. The lower latency in phases C/D is unexplained (single run; not claimed as an improvement) |
| Package | `dist\InteractiveScrolling-0.16.0a1-windows-x64.zip`: **166.4 MB** (405 MB unpacked); `--self-test` PASS with an empty data folder; not signed; nothing uploaded |
| Known defects | none open from this brief. Four pre-existing defects were found and fixed (Audit 019) |
| Remaining limitations | camera rate unmeasured in 016A; no clean computer; no second computer; the gaze engine on the UI thread; all real-data numbers comparative; C: nearly full |
| Update commands | `git pull`; `.venv\Scripts\python.exe -m pip install -e .`; start with `.venv\Scripts\python.exe -m interactive_scrolling` |
| Extension reload | **not needed** (still 0.7.0) |
| Integration Audit 019 | `docs/audits/INTEGRATION_AUDIT_019.md` |

---

## Section H: Technical consultation and next run

Only the questions where your answer changes the work.

**1. Architectural decisions to discuss**

* **Circle needs an interaction decision before more engineering.** Geometry gives about
  2 false circles a minute in ordinary use, and production fires swipes inside circles. My
  recommendation is a short **pause before the circle** (the hand still for about 0.3 s). It
  is the cheapest cue that a swipe never has. The alternatives are a pose, or 1.5 turns
  (slower to perform).
* **Gaze off the UI thread** in 016B, before any gaze model work.
* **Watch Studio hosting prototype**: worth one 016B checkpoint, not more, until the identity
  question is decided.

**2. Experimental priorities for 016B (in order)**

1. **The production baseline at the movement level** on D016-01…03 and S1, split into the
   *rhythm* and *flick-with-dwell* strata. Everything else is compared to it.
2. **Exposure first.** Per-take unique fps and brightness against misses. If missed first
   strokes cluster in low unique fps or blurred frames, light is the fix, not an algorithm.
   016A's tracker lab points this way.
3. **A learned stroke/return arbiter** (forest or boosting on causal features plus hand
   configuration at the turn), with deliberate reversals (D016-02) as hard negatives and
   leave-one-session-out validation.
4. **Double Fist v2 on D016-05**: sensitivity per hand; a product decision only after the
   holdout.
5. Circle, only after decision 1.
6. Gaze accuracy against the G sessions.

**3. Approaches to reject**

* Hand-written phase rules tuned on synthetic data (falsified in 016A).
* A long global cooldown, or any Adaptive Intent Lock as a standalone mechanism.
* Geometry-only circles.
* Per-frame handedness for any hand-specific action.
* Alternative heavy trackers before exposure is ruled out.

**4. Assumptions to reconsider**

* *"Returns are slower than strokes."* False for flicks with a dwell.
* *"The camera gives 30 observations a second."* Unproven in evening light: measure it.
* *"The Essential set is enough for the new gestures."* It was not, hence D016-05.
* *"More model capacity will fix the phase lock."* The ambiguity is in the signal. The data
  must carry the cue (configuration, timing), or the interaction must remove it.

**5. Data that resolves the remaining uncertainties**

| Uncertainty | Resolved by |
|---|---|
| Is the camera rate the main cause? | pilot plus the frame truth in every take |
| Style strata | D016-01 |
| Deliberate reversals | D016-02 |
| False commands | N1, S1 |
| Gestures | D016-05 |
| The other hand | D016-07 |
| Independent confirmation | the holdout, once, for one frozen candidate |

---

## Delivery state

| Item | Value |
|---|---|
| Code tested | `05c5760` (the last code commit); the documentation commit on top changes no code |
| Final full suite | **1177 passed, 0 failed, 6 skipped** (5 physical-webcam tests, 1 opt-in real-YouTube test), `--basetemp` on E: (`reports/b16a/final3_suite.txt`) |
| Regression gate | no regression in all five configurations (`reports/b16a/final_gate.txt`) |
| Lint / format | ruff clean |
| Commits | 16 on top of `9bb8c47` (Brief 015.2 delivery, = `origin/main` at the start) |
| Push | attempted at the end of the run (result reported with the final HEAD in the delivery message) |
| CI | not claimed |
