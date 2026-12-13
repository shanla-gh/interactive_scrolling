# Motion lifecycle and recovery research (Brief 016A, M156, M159, M160)

**Nothing in this document changed production recognition.** The regression gate passes in
all five configurations at the end of the brief. Every candidate here is research code under
`src/interactive_scrolling/research/`, reachable only from the lab scripts.

Data: synthetic trajectories (assumptions recorded), and the six development landmark
recordings (Briefs 006–013; weak labels from prompts). H013-01 is spent and was not opened;
no holdout was read (the lab refuses them).

## 1. The production lifecycle and the phase lock

A finger swipe is recognised when the fingertip travels at least 0.8 palm lengths with enough
peak speed and straightness, while the hand is in the pointing pose. The movement back (the
*return*) is suppressed by temporal order: a movement opposite to the previous command, soon
after it, is a return (with the Brief 014 arbiter: unless it is faster than the stroke).

The **phase lock** (Brief 014): if the first stroke of a series is missed — the pose was not
yet "pointing", the hand entered moving, the tracker dropped frames — there is no previous
command, so its return is read as a command in the opposite direction. From then on every
return looks like the "stroke" and every stroke like its "return": the whole series is
inverted.

## 2. Synthetic trajectories (`research/trajectories.py`)

21 scenarios rendered through the real landmark → motion → gesture code. Assumptions
(recorded in every scenario and in every lab report): minimum-jerk strokes; a rigid hand
translated in the image; palm length 95 px; **returns slower than strokes**; pose loss modelled
as a curled index; padded cameras as exact repeats; 0.4 px landmark jitter.

The production engine reproduces the phase lock **deterministically**: `missed_first_up`
gives 6 × Down and 0 × Up; `dropout_first_stroke` 5 × Down.

| On 21 scenarios (86 intended commands) | correct | misread returns | longest lock | latency p50 / p95 |
|---|---|---|---|---|
| production | 61 | 22 | 6 | 0.167 / 0.233 s |
| PhaseLifecycle (candidate) | 79 | 7 | 2 | 0.140 / 0.187 s |

## 3. The fundamental ambiguity

From the 2D fingertip trajectory alone, *after a missed stroke*, the return of an upward stroke
and a deliberate downward stroke are the same signal: a downward movement after a rest. What
can break the tie:

1. **Seeing the stroke** anyway (pose-independent tracking of the fingertip): if the stroke is
   observed, its return is known to be a return. Fails when the stroke is not tracked at all.
2. **Kinematic asymmetry**: strokes faster than returns. True in rhythmic series of these
   recordings; **false for flicks** (section 5).
3. **Hand configuration**: the finger relaxes or the wrist rotates on the way back. Not yet
   measured (needs annotated video).
4. **The person's own timing**, learned from data (section 6; `TEMPORAL_ML_RESEARCH_016.md`).
5. **Interaction design**: e.g. confirmation feedback (the RGB hand, M162) makes a missed first
   stroke visible to the user immediately, so they can repeat it before the series locks.

No single cue is reliable for every style in the data. This is the reason not to promote any
lifecycle change in 016A.

## 4. The candidate: PhaseLifecycle (`research/lifecycle.py`)

* Fingertip segmentation independent of the pose classifier (strokes are seen even when the
  pose says "not pointing"); engagement gating (a hand must be raised and moving, then rest).
* A **series phase** with evidence: the first movement after a rest is the stroke, unless the
  speed evidence (peak speed against the previous movement, log-odds 0.83 / 0.17) says it is the
  faster of the two; re-phasing when the evidence turns.
* Repeat skipping (at most two consecutive repeated observations), "nobody returns twice"
  (two same-direction movements in a row cannot both be returns), reversal upgrade when the
  hand travels beyond the series start.
* Open palm / fist frames disengage.

### Results on real data (development recordings, `reports/b16a/lab_dev_*.json`)

| recorded frame rate | segment correct | wrong | extra | negative events | directional finger rows | movements correct | misread returns | longest lock | latency p50 / p95 |
|---|---|---|---|---|---|---|---|---|---|
| production | 143 / 201 | 23 | 15 | 19 | 104 / 140, 22 wrong | 138 / 273 | 23 | 5 | 0.255 / 0.897 s |
| production + arbiter | 135 / 201 | 19 | – | 16 | – | – | – | – | – |
| **PhaseLifecycle** | **95 / 201** | **52** | 19 | 18 | **95 / 140, 51 wrong** | 98 / 273 | **52** | 6 | 0.112 / 0.463 s |
| no re-phasing | – | – | – | – | 88 / 140 | 94 / 273 | 54 | 4 | – |
| first prior 4 | – | – | – | – | 92 / 140 | 97 / 273 | 51 | 6 | – |

(The candidate has no fist, open-hand, half-heart or stop detectors by design, so the
segment total understates it on those rows; the directional finger rows compare like with
like.) The same ordering holds at 15 fps, with 10 % frame loss and with every other frame
repeated.

**Verdict: rejected.** Better on synthetic data, worse on real data. The synthetic
improvement did not transfer.

## 5. Why it failed — the failure timelines (`scripts/lab_timeline_016.py`)

`screenshots/brief016a/timeline_*.png` (local; not committed) plot the fingertip, the weak
movement labels and each candidate's events, classified by the lab's own matching rules.

* **Flicks with a dwell** (`b13_flick_up_x5`, right hand): the hand flicks up, **holds 0.5–0.8 s
  at the top**, then returns **as steeply as it went up**. Production: 8 of 9 correct, 0
  misread. PhaseLifecycle: 1 correct, then **every return read as Down** (6 misread). Two of
  the candidate's assumptions are false here: "returns are slower" (they are not) and "a
  movement after a rest starts a new phase" (the dwell at the top is a rest).
* **Rhythm** (`b13_rhythm_up_x6`, right hand): the canonical lock. Production: 0 of 11, every
  return read as Down (5 misread). PhaseLifecycle: 8 of 11 (3 misread).

The two styles need opposite answers from the same position signal. Lesson for 016B: the
synthetic catalogue must include the dwell-then-fast-return style, and no lifecycle rule should
be judged on synthetic data alone. The weak labels also have two visible artifacts: a tracking
gap counted as a movement, and small mid-return wiggles split into extra movements. Annotated
data (016B) replaces them.

## 6. Adaptive Intent Lock (research question, not implemented in production)

The idea: after a confirmed command, briefly require stronger evidence for the opposite
direction, with the window adapted to the person's measured return timing — instead of a
long global cooldown (which the brief excludes, and which would block deliberate reversals).

What the data says:

* It cannot fix the canonical lock: the lock begins when the **first** stroke is missed, so
  there is no confirmed command to anchor the lock.
* For flicks with a dwell, the window would have to cover about 1 s after the stroke (dwell +
  return), long enough to block a deliberate quick reversal (`b13_up_then_down`).
* The production `partial_return` memory (2.5 s) already plays this role for detected strokes.

Recommendation: do not build it as a standalone mechanism. If 016B data shows per-person return
timing is stable, use it as a *feature* of a learned arbiter (section 6 of
`TEMPORAL_ML_RESEARCH_016.md`), scored against deliberate reversals.

## 7. Circular Refresh candidate (M159; `research/circle.py`)

Signed angular accumulation around the trajectory's own centre over a sliding window; radius,
ellipse aspect, monotonic direction and duration bounds; one event per completed revolution.
Not connected to Live Control.

| version | synthetic: exactly 2 events for 2 revolutions (48 clips: cw/ccw, circle/ellipse, 3 speeds, 2 sizes, finger/hand) | synthetic negatives (swipes, half / ¾ / ⅓ circles) | false circles in 19.6 min of real development data (no circles performed) |
|---|---|---|---|
| v1 (sweep ≥ 300°) | 48 / 48 | 0 | finger 190, hand 93 |
| + circularity ≥ 0.65 | 48 / 48 | 0 | finger 73, hand 51 |
| + radius ≥ 0.5 palm (v2) | 44 / 48 | 0 | finger 41, hand 31 |
| + continuous motion (v3) | 44 / 48 | 0 | finger 37–40, hand 29–31 |

**Finding:** a real swipe and its return trace a *rounded loop* (different paths out and back,
without a full stop at the turn). Geometry alone does not separate a circle from a looping
swipe in this data: about 2 false circles per minute at best. Tuning stopped there — more
tuning on the same development data would fit it.

**Arbitration** (CP 159.2): during the 24 synthetic finger-circle clips (48 revolutions), the production engine
emitted 32 directional swipes. A circle gesture would therefore collide with swipes today.
Delaying every swipe to wait for a possible circle is excluded by the brief.

For 016B: real circles (D016-05) to measure sensitivity, and a disambiguating cue — a start
dwell, a dedicated pose, or 1.5 revolutions — chosen with the Director.

## 8. Double Fist and hand state (M160; `research/hand_state.py`)

Right hand → speed 1× / 1.5×; left hand → Auto Scroll. Not in production; Open Palm timing
untouched.

* **Anatomical handedness** in the recordings: the MediaPipe label agrees with the hand used in
  most frames, but per-frame disagreement is 1.6 % and 3.4 % (right-hand sessions) and 0.3 %
  and **9.9 %** (left-hand sessions). A per-frame label would send about one left-hand frame in
  ten to the right-hand action. The candidate tracks the hand and takes the majority label of
  its recent frames; an unclear hand is **withheld**, never guessed.
* Close → **open** → close, release 0.08–0.6 s, whole gesture within 1.4 s, still hand.

| version | synthetic (18 clips: both hands, releases 0.10–0.80 s, slow, single, moving, 10 % flipped labels) | production events on the same clips | false double fists in 19.6 min real |
|---|---|---|---|
| v1: any non-fist release | 18 / 18 | none | **28** (pointing swipes, thumbs-up: the pose classifier flickers fist ↔ pointing) |
| **v2: open-hand release** | 18 / 18 | none | **0** |

The release (≤ 0.6 s) is shorter than the production stop hold (0.8 s), and production emitted
nothing on any double-fist clip: no pause, no scroll. Sensitivity on real double fists is
**unknown** (whether the classifier reaches "open" during a quick release): D016-05 has 8.

## 9. Recommendations for 016B

1. Annotate D016-01…07 first; evaluate every candidate at the movement level with the frozen
   rules (`RESEARCH_EVALUATION_PROTOCOL_016.md`).
2. Treat the rhythm and flick-with-dwell styles as separate strata in every report.
3. Prefer a learned arbiter over hand-written phase rules, with the deliberate reversals as a
   hard constraint.
4. Double Fist v2 is the most promising new gesture (0 false in 19.6 min); verify sensitivity
   on D016-05 before any product decision. Circle needs a design decision first.
