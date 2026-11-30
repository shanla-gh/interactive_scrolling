# Motion failure analysis — Brief 014 (new real recordings)

Data: the two Brief 013 sessions (development, right and left hand, 274 s each). Tools:
`motion_trace_013.py` (frame-level), `motion_eval_014.py`, `motion_strokes_014.py`.
Evidence charts are in `screenshots/brief014/` (not committed).

## 1. The dominant failure: a phase lock after a missed first stroke

Rhythmic upward scrolling (right hand) gives **5 Down, 0 Up** on the 0.13 engine. Frame-level
timeline (`b13_rhythm_up_x6`, segment 14):

```
2.320 pointing  index_swipe_up    rejected: pose not held (pointing finger required) 0.333 / 0.5
3.023 pointing  EVENT index_swipe_down          <- the return of the missed up
3.885 pointing  index_swipe_up    rejected: return movement after previous swipe
5.602 other     EVENT index_swipe_down
5.695 pointing  index_swipe_up    rejected: return movement after previous swipe
...             (repeats for every stroke)
```

The first upward stroke is missed. Its natural return qualifies as Down. Every later real Up is
then treated as the *return* of that false Down, and the next return becomes Down again. The
same mechanism explains the left-hand `b13_left_x4` segment (first Left lost as `not_armed`,
then 5 Right, 0 Left) and most of the 22 wrong-direction events.

Brief 013's partial-stroke memory does not cover this case. It only remembers a rejected
stroke made with the pointing pose held for at least half its frames, and fast real strokes
often lose the pose label (section 3).

## 2. Can the return be told apart from the stroke?

| Cue (fingertip, vertical, development data) | Separation |
|---|---|
| Amplitude | none (median 1.15 palms, both) |
| Peak speed / duration | strokes faster and shorter on average, distributions overlap |
| Stroke faster than its own return (pairwise mean speed) | 224 / 270 pairs (83 %) |
| Pause at "home" before the stroke | 152 / 275 (55 %, chance) |
| Pointing-pose share | identical (median 0.5) |
| Logistic model, causal features, trained on one session, tested on the other | 75 % (below the speed rule) |

Speed-based arbitration, applied at decision time, held back 8 real strokes for every 5 returns
(X2, rejected). **On these recordings an individual movement is often ambiguous between stroke
and return.** The reliable signal is temporal order: the first movement of a cycle is the
stroke. The system therefore depends on not missing the first stroke.

## 3. Why first strokes are missed

Rejections in the prompted direction (development data): too short 94, **pose 41**, return 28
(real strokes suppressed in a locked phase), cooldown 13, diagonal 6, not armed 5, tracking
lost 5. In addition, about 40 vertical strokes were committed to a horizontal direction at
onset and rejected as diagonal.

* **Pose under motion:** about half of the real strokes carry the pointing label in under
  50 % of their frames. Relaxing the pose rule lets returns and wind-ups through as well:
  wrong 22 → 37 / 42 (X3).
* **Tracking loss:** the hand is present in 55–100 % of the frames of failing segments. For
  example, the left-hand rhythmic-up segment has the hand in 233 of 421 frames. Information
  the camera did not deliver cannot be recovered by recognition.
* **Whole-hand strokes with an open palm** are excluded by the stop-pose rule (it protects the
  Play/Pause release). The Director's whole-hand swipes used an open palm, so whole-hand
  recall is 3–4 / 8 on development data and **0 / 8** on the independent recording.
* **Direction commitment at onset:** re-committing to the dominant axis (X5) raised
  duplicates instead of recall.

## 4. Duplicates

Time-aligned scoring found **0 true duplicates** (no stroke produced two events) on the
development data and on H013-01. The prompt-based "duplicates" (9) are extra repetitions the
Director made beyond the prompt. For example, the flick-up segment contains 9 upward fingertip
movements of at least 0.8 palms for a prompt of 5, about 1.2 s apart.

## 5. False positives in ordinary activity

Development data, default settings: 8 recognitions in 150 s (3.2 per minute): Right 2, Down 2,
Left 2, Up 1, plus Down 1 in the "small up that must not count" segment. These are engine
recognitions: in Live mode each would be dispatched as a browser command. Finger-only and
hybrid styles: 3 in 150 s (1.2 per minute). Independent recording: **0 in 75 s**. There is no
30-minute negative recording, so the target (zero in 30 minutes) cannot be assessed.

## 6. Latency decomposition

| Component | Measured | Source |
|---|---|---|
| Camera frame interval | median 32 ms, p95 50 ms, max 86 ms (5 % of intervals > 50 ms) | new recordings |
| Capture → landmarks → engine (processing) | 10.1 ms median (inference about 9 ms) | full-app replay, Brief 013 |
| Stroke start → stroke qualified (movement itself) | median 0.175 s, p95 0.369 s | development data |
| Qualified → confirmed (**decision delay**) | median 0 s, **p95 0.528 s** | development data |
| … Up strokes | 0 of 47 waited | |
| … Down strokes | **43 of 46 waited**, median 0.37 s, p95 0.53 s | |
| Dispatch → verified browser result | 150.6 ms (scripted 150 ms browser + about 1 ms) | full-app replay, Brief 013 |

The Down wait is the **flick recovery rule**. A stroke that ends with the finger reading as
curled is confirmed only when the finger re-extends or the fingertip starts back by 0.25
palms. The rule exists to tell a deliberate finger flick from a finger simply curling. For the
Director's downward strokes, the pose reads curled at the bottom, so the Down is decided only
when the return begins. Shortening the recovery distance to 0.1 palms reduced the p95 to
0.464 s at the cost of one more wrong event (X9, not adopted). The Brief 013 figure (607 ms
p95) is the same component measured on the 12 gestures of the full-app replay recording, a
different dataset with the same definition (qualified → confirmed).

## 7. What would change the picture

1. Fewer missed first strokes: pose robustness during fast motion, or a pose-independent
   finger signal that does not also admit returns. Neither was found in this brief.
2. Recovery from a wrong phase without holding back real strokes: needs an intent cue that
   the motion does not provide (section 2). Candidates for the Director: a deliberate finger
   shape held at the start of a scrolling series, or a short dwell before the first stroke.
   Neither is implemented: both change the interaction and need the Director's decision.
3. Whole-hand swipes with an open palm: conflicts with Play/Pause; needs a design decision.
