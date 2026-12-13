# Temporal ML research (Brief 016A, M157)

**Feasibility evidence, not an accuracy claim.** The labels are weak (prompted direction), from
one person, on six development recordings. No protected recording was trained on or opened.

## 1. The task

The phase lock is one decision: **at the moment a recognizer must decide**, is this movement an
intended stroke or the natural return of the previous one? Each example is one movement that
reaches the production decision distance (0.8 palm lengths along its axis); label 1 = stroke
(towards the prompt), 0 = return.

## 2. Features without leakage (`research/features.py`)

18 features, all **causal**:

* the current movement **up to the decision frame only** — elapsed time, peak and mean speed,
  straightness, share of pointing / open-or-fist frames, palm share of the travel, index
  flexion change, dwell before it;
* movements that **ended before it** — whether one exists, whether it was opposite, its
  amplitude, peak speed, the gap, the speed ratio *over the same elapsed time*, how far the
  current movement went beyond the previous one's start;
* position in the series, frame interval.

Never used: the movement's final amplitude, duration or end (the future), the prompt direction
(the label). Features are expressed relative to the movement's own direction, so a model cannot
learn "up prompts". A unit test cuts the recording right after a decision and checks that the
features are identical (`test_features_are_causal_truncating_the_future_changes_nothing`);
another checks that up and down series give the same features.

## 3. Validation

* **Leave one recording out** (the group). A recording's frames are correlated; random frame
  splits would put neighbouring frames of one movement on both sides. Standardisation is fitted
  inside each fold. A unit test checks that no fold trains on its held-out group.
* Reported: accuracy, **balanced accuracy**, recall per class.

## 4. Results (`reports/b16a/ml_dev.json`, `ml_dev_aug.json`)

447 decision-point examples (233 strokes, 214 returns) from 6 recordings (14–158 per recording).

| model | balanced accuracy | stroke recall | return recall | inference |
|---|---|---|---|---|
| majority class | 0.500 | 1.000 | 0.000 | – |
| rule: temporal order (production assumption) | 0.533 | 0.206 | 0.860 | – |
| rule: faster than the previous (Brief 014 arbiter) | 0.755 | 0.777 | 0.734 | – |
| logistic regression (numpy) | 0.787 | 0.794 | 0.780 | < 30 µs |
| random forest (`cv2.ml`) | 0.789 | 0.807 | 0.771 | < 30 µs |
| boosted trees (`cv2.ml`) | 0.798 | 0.807 | 0.790 | < 30 µs |
| random forest + time-scale augmentation | **0.807** | 0.828 | 0.785 | < 30 µs |

*Temporal order* scores near chance on these examples because many decision-point movements
come after the series is already running: order alone cannot tell which phase the series is in.

Logistic weights (all data, standardised): peak speed +1.50, previous peak speed −1.31,
gap +0.50, previous exists +0.49, index flexion change −0.45. **The relative speed of the two
movements carries most of the signal**, which is the Brief 014 arbiter's idea; learned models
add about 3–5 points over it.

**Augmentation**: time-scaled copies (×0.8, ×1.25) of the *training* recordings only (the
held-out recording's copies are excluded inside each fold). Physically meaningful: people
stroke faster or slower; landmark geometry is unchanged. +1.8 points for the forest; within
noise for the others.

## 5. What this means

About **one decision in five is still wrong** — not good enough to promote: a lifecycle
reading every fifth return as a command would be worse than production on rhythm-free use.
The models are tiny and fast enough for the live path, and they generalise across recordings
about as well as within them, which makes the approach worth repeating on annotated 016B data
with:

* hand-configuration features at the turn (finger relaxation, wrist rotation), which the
  current landmarks support but weak labels cannot validate;
* the dwell-then-fast-return style as its own stratum (`MOTION_LIFECYCLE_RESEARCH_016.md` §5);
* deliberate reversals as hard negatives;
* per-person calibration only if leave-one-*session*-out shows it is stable.

## 6. Reproduce

```
python scripts/ml_lab_016.py --set dev-all --json reports/b16a/ml_dev.json
python scripts/ml_lab_016.py --set dev-all --augment 0.8,1.25 --json reports/b16a/ml_dev_aug.json
```

Each report records the code revision, dataset file hashes, feature list, validation scheme
and environment. Models persist with their feature list (`Logistic.save` refuses to load a
model trained on another feature set).

Failed along the way: the first boosted-trees wrapper predicted one class for everything — a
wrong OpenCV output flag in my code (`STAT_MODEL_RAW_OUTPUT` returns the class), fixed to
`DTREES_PREDICT_SUM`. Not a model result.
