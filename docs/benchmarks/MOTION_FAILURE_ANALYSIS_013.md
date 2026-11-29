# Motion failure analysis — Brief 013

**Reported failure (the Director):** an upward finger swipe was not recognised, and its natural
downward return was then recognised as **Down** (Previous Short). Rapid flicks were sometimes
missed.

Tools: `scripts/motion_trace_013.py` (frame-level trace: pose, fingertip, candidates,
rejections, events), `scripts/motion_lab_013.py`, `scripts/motion_features_013.py`, plus the
local analytics of the Director's real sessions (counts only; no images).

## 1. The engine before Brief 013 (0.12.0b1)

* `DirectionalSwipeRecognizer` with one detector per control style. The finger detector
  follows the index fingertip of a pointing hand. Other detectors: hand (shape-free), fist and
  palm.
* Stroke lifecycle: a stroke starts above a start speed along its dominant axis, is measured
  from where the point last rested, and its direction is committed at the start. It is
  confirmed when the displacement reaches the distance threshold and the peak speed, direction
  ratio, pose fraction and maximum duration all pass. Otherwise it is rejected (TOO_SHORT, POSE,
  TOO_SLOW, TOO_LONG, DIAGONAL, NOT_ARMED, COOLDOWN).
* Return suppression: after a **confirmed** swipe, `_LastSwipe` remembers it for 1.2 s, and
  every opposite stroke is a return until the point is back near the start and settles.
* Quick Calibration could set separate up and down distances and a speed floor from the
  user's demonstrations.

## 2. Mechanism A: the return memory only existed for confirmed strokes

When the upward stroke was **rejected** (too short, pose lost for part of the stroke, too long),
no cycle was opened. The return, which is about as fast and as long as the outward stroke, was
then a fresh downward stroke that qualified on its own and became **Down**.

Evidence:

* **Real sessions (local analytics, 11 sessions, 27–29 Nov 2026):** of 258 confirmed swipes,
  **77** came within 1.5 s of a *rejected* opposite candidate with no confirmed opposite
  swipe. Only **1** came after a *confirmed* opposite swipe, which the existing memory
  suppresses. The analytics are unlabelled, so these 77 are candidates for the reported
  failure, not proven errors: some may have been intended reversals.
* **Synthetic reproduction** (`tests/unit/test_gesture_engine.py`,
  `test_the_same_return_was_a_downward_swipe_before_brief_013`): a pointing fingertip moves up 0.45 × the distance
  (rejected TOO_SHORT), then returns down at the same speed. With the Brief 012 behaviour
  (`partial_return = 0.0`) the return **is** confirmed as Down, which reproduces the report.
* Frame-level example from the traces (`054657`, development recording): `0.00 rej
  index_swipe_down pose 0.25 of 0.5`, `0.31 rej index_swipe_down too_short 0.247 of 0.5
  palms`, then `0.40 CONF index_swipe_up`. Rejected candidates of one direction directly
  before a confirmed opposite stroke are common in real motion.

## 3. Mechanism B: the personal calibration made down far easier than up

The Director's saved calibration was up 0.79 palms, down 0.50 palms, minimum speed
1.2 palms/s. Downward returns and wind-ups then qualified much more easily than real ups. A
false Down opened a return cycle that suppressed the following real Up as *its* return. The
error cascaded.

Evidence (development recordings, `MOTION_EXPERIMENTS_013.md` E0): with this calibration the
finger ups score **4/8 correct, 4 wrong** (default settings: 8/8, 0 wrong). The total is
59/81 correct, 9 wrong (default: 65/81, 1 wrong).

**Recorded reproduction of the reported symptom** (evidence item 1,
`01_failure_reproduction_ups_become_downs.png`): in development recording `053533`, the four
prompted finger ups give **0 Up and 4 Down** on 0.12.0b1 with the Director's calibration. On
0.13.0b1 they give **4 Up and 0 Down**. In the other finger recording (`054657`) the ups are
correct on both versions.

## 4. Mechanism C: fast flicks are rejected before they start

* **NOT_ARMED:** a hand that is already moving when it is detected (re-acquired after a short
  tracking loss) cannot start a stroke. This is a safety rule against hands entering the frame.
  Trace example: `63.64 rej index_swipe_up not_armed hand was already moving when it was
  detected`.
* **POSE fraction:** during a fast flick the pointing pose is often not recognised in enough
  frames (motion blur): `rej … pose 0.0 of 0.5 fraction`.
* **Frame rate:** at 30 fps a 150 ms flick gives about 4 frames. The synthetic 15 fps
  degradation gives 9 wrong-direction results in every variant tried, including the baseline
  (unresolved).

## 5. What was changed (0.13.0b1)

1. **Motion cycle for missed strokes (E1e):** a rejected outward *finger* stroke opens a cycle
   when it reached ≥ 0.5 × the distance, kept the pointing pose (origin and ≥ 50 % of frames),
   reached the minimum peak speed and does not overwrite an open cycle. The opposite stroke is
   a return unless it goes past the partial stroke's start by 1.0 × the distance (a deliberate
   reversal). Returns after a partial stroke are followed while they move, not rejected at the
   threshold, so a deliberate stroke that continues is still judged on its own.
2. **Bounded personal calibration (E2i):** distance floor 0.5 palms (unchanged), speed floor
   1.8 palms/s, and the two directions of an axis at most 1.2 × apart (the smaller is raised).
   Saved settings are migrated once (settings version 6) with a visible notice. A reset is
   available as before.
3. Mappings, the open-palm fixes (Brief 012) and every other rule are unchanged.

## 6. What is not resolved

* Mechanism C (NOT_ARMED after tracking loss, pose loss in fast flicks, 15 fps): not
  resolved. Relaxing NOT_ARMED would let a hand entering the frame produce a swipe, which is
  the reason the rule exists. It needs labelled fast-flick recordings (Brief 013 session,
  prompts `b13_flick_up_x5`, `b13_flick_down_x5`) before any change.
* The effect of change 1 on real data is **unmeasured**. The development recordings contain no
  segment where an outward stroke is missed and then returned (section 2 shows the mechanism
  in real usage only through unlabelled analytics). Prompt `b13_small_up_no_command_x4` in the
  new session records exactly this case.
