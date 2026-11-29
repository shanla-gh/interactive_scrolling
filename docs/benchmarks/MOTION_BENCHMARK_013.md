# Motion benchmark — Brief 013 (Motion Engine 3.0, 0.13.0b1)

## Evaluation data and conditions

* **Development recordings only** (4 recordings, one person, this computer, 30 fps camera):
  81 expected directional gestures (finger, fist and open-hand strokes, reversals), 3 stop
  poses, and 249 s of negative activity (rest, pointing, thumbs-up, fist repositioning, opening
  and closing the hand, lowering it out of view, natural movement). The engine was tuned on
  these recordings in earlier briefs and inspected frame by frame in this one. **This is not
  an independent evaluation.** The Brief 013 recording session exists but has not been
  recorded.
* Two configurations: **default** (shipped settings) and **personal** (the Director's saved
  Quick Calibration from the failure sessions: up 0.79, down 0.5 palms, speed 1.2 palms/s).
  Before = 0.12.0b1, after = 0.13.0b1. Tool: `scripts/motion_lab_013.py`
  (`reports/b13/lab_final_detail.json`; the run is reproducible and gave identical numbers
  twice).
* Synthetic degradations (frames dropped to 20 or 15 fps, 10 % random frame loss) are reported
  separately. They are not physical measurements.

## 1. Headline (recorded frame rate)

| | Default before | Default after | **Personal before** | **Personal after** |
|---|---|---|---|---|
| Correct / expected | 65/81 | 65/81 | 59/81 | **65/81** |
| Wrong direction | 1 | 1 | **9** | **1** |
| Duplicates (extra) | 6 | 6 | 8 | 7 |
| Commands in 249 s of negative activity | 11 | 11 | 13 | 11 |
| Finger up | 8/8 | 8/8 | **4/8, 4 wrong** | **8/8, 0 wrong** |
| Finger down | 18/18 | 18/18 | 18/18 | 18/18 |

The default configuration is **unchanged**: identical numbers, and the regression gate
against the frozen 0.6.0b1 baselines is clean in all five configurations. The personal
configuration, the one the Director used when the failure was reported, improves to the
default's level. All of that improvement comes from the **calibration bounds**. The motion-cycle
memory for missed strokes changes nothing on these recordings, because they contain no missed
outward stroke followed by its return (see `MOTION_EXPERIMENTS_013.md`, E1e). Its effect is
shown only synthetically.

## 2. Per-direction recall and precision (all detectors together)

Recall = correct ÷ expected. Precision = correct ÷ (correct + duplicates + opposite-direction
events in other segments + events in negative activity). Perpendicular events in other
segments are not attributable to one direction and are not counted, so precision is slightly
optimistic.

| Direction | Default (before = after) recall / precision | Personal before recall / precision | Personal after recall / precision |
|---|---|---|---|
| Up | 17/20 (0.85) / 0.85 | 13/20 (0.65) / 0.72 | 17/20 (0.85) / 0.85 |
| Down | 24/30 (0.80) / 0.80 | 25/30 (0.83) / 0.71 | 24/30 (0.80) / 0.80 |
| Left | 11/14 (0.79) / 0.79 | 11/14 (0.79) / 0.61 | 11/14 (0.79) / 0.79 |
| Right | 13/14 (0.93) / 0.77 | 10/14 (0.71) / 0.63 | 13/14 (0.93) / 0.72 |

**Target CP 96.4: at least 95 % recall per direction and 95 % precision. Not met.** The
missing recall is mostly **fist** strokes (down 3/8, up 5/8, left 5/8) and reversal segments.
Finger strokes alone: up 8/8, down 18/18. With so few examples a per-direction rate has wide
uncertainty: 8/8 is consistent with a true rate as low as about 69 % (95 % one-sided bound).

## 3. Confusion summary per row (personal, before → after)

| Row | Expected | Correct | Opposite | Duplicates | Perpendicular / static |
|---|---|---|---|---|---|
| finger up | 8 | 4 → **8** | 4 → **0** | 0 → 0 | 0 → 0 |
| finger down | 18 | 18 → 18 | 0 → 0 | 4 → 3 | 2 → 2 |
| finger reversal up | 4 | 4 → 4 | 0 → 0 | 1 → 1 | 0 → 0 |
| finger reversal down | 4 | 4 → 3 | 0 → 0 | 1 → 1 | 0 → 0 |
| fist up | 8 | 5 → 5 | 0 → 0 | 0 → 0 | 1 → 0 |
| fist down | 8 | 3 → 3 | 1 → 1 | 0 → 0 | 0 → 0 |
| fist left | 8 | 5 → 5 | 0 → 0 | 0 → 0 | 0 → 0 |
| fist right | 8 | 7 → 7 | 0 → 0 | 0 → 0 | 0 → 0 |
| open hand left | 6 | 6 → 6 | 0 → 0 | 1 → 1 | 0 → 0 |
| open hand right | 6 | 3 → **6** | 4 → **0** | 1 → 1 | 0 → 0 |
| stop pose | 3 | 0 → 0 | — | — | — |

The stop pose scores 0/3 in every configuration. In those recordings the hand is tracked in
only 122 of the 302 stop-segment frames, and the open pose is seen in 46. This is a recording
limitation that predates this brief. The open-palm Play / Pause behaviour (Brief 012 fixes) is
covered by its own unit, integration and browser tests, and none of its code changed.

## 4. Wrong direction, duplicates, negative activity (targets: zero observed)

| Measure | Default | Personal before | Personal after | Target |
|---|---|---|---|---|
| Wrong direction | 1 (fist down) | 9 | 1 (fist down) | 0: **not met** |
| Duplicates | 6 | 8 | 7 | 0: **not met** |
| Opposite command inside a prompted finger / open-hand segment (a return or wind-up taken as a command; not separately labelled) | 0 | 4 (finger up) + 4 (open hand right) | 0 | 0: met on this data only |
| Commands during negative activity | 11 in 249 s | 13 | 11 | 0 in ≥ 30 min: **not met**, and only 4 min of data |

Negative-activity commands after the change: right 4, down 2, left 2, stop 2, up 1. Sources
include pointing at rest, thumbs-up, fist repositioning, opening and closing the hand,
lowering the hand out of view, and natural movement.

## 5. Latency (development replay)

Confirmation time = stroke duration + engine decision delay (from the stroke's start), over
every confirmed directional event:

| | n | median | p90 | p95 | p99 | max |
|---|---|---|---|---|---|---|
| Default | 71 | 0.258 s | 0.686 | 0.784 | 0.915 | 1.265 |
| Personal after | 72 | 0.241 s | 0.640 | 0.784 | 0.915 | 1.265 |

The CP 96.4 target (p95 below 200 ms *after a discernible stroke*) refers to the decision delay
after the movement, not including the movement itself. That component is measured by the
full-application benchmark (`PERFORMANCE_013.md`). Here the whole stroke is included, so these
values are not comparable with the target.

## 6. Synthetic degradations (personal, before → after)

| | Correct | Wrong | Finger up |
|---|---|---|---|
| 20 fps | 53 → 59 | 10 → 4 | 3/8 → 7/8 |
| 15 fps | 59 → 60 | 9 → 9 | 4/8 → 4/8 |
| 10 % loss | 55 → 63 | 12 → 3 | 4/8 → 8/8 |

The 15 fps case is **unresolved**: 9 wrong in every variant, including the default settings.

## 7. Synthetic reproductions of the reported failure (unit tests)

`tests/unit/test_gesture_engine.py`, which are synthetic landmark streams, not physical
accuracy:

| Test | 0.12.0b1 | 0.13.0b1 |
|---|---|---|
| Missed up (0.45 × distance) then natural return | **Down** (the reported failure) | no command; "return after an unfinished swipe" |
| Deliberate down after a missed up (190 px) | Down | Down |
| Slow pointing wind-up before an up flick | Up | Up (the wind-up does not hide the flick) |
| Repeated ups with natural returns | n × Up | n × Up |

## 8. Status

* Implemented and automatically tested: yes.
* Real-recording verified: only on development recordings (above).
* Independent evaluation: **none yet**. The commands are in `BRIEF_013_VALIDATION.md`.
* Human verification by the Director: pending.
