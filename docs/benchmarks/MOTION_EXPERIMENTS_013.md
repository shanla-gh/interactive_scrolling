# Motion experiments ledger — Brief 013

Every experiment run for the Brief 013 Motion Engine work, **including the ones that made things
worse**. Tool: `scripts/motion_lab_013.py` (raw output `reports/b13/lab_*.json`, not committed).

## Data and its limits (read first)

* **Recordings:** the four gesture recordings in `recordings/` (`gestures_20261126_053533`,
  `gestures_20261126_054657`, `gestures_s5_left_20261127_135337`,
  `gestures_s5_right_20261127_135040`): 81 expected directional gestures, 249 s of negative
  activity. They are **development data**: the earlier briefs tuned the engine on them and this
  brief inspected them frame by frame. **None of the numbers below is an independent
  evaluation.** The Brief 013 recording session (`record_gestures.py --session 13`) is ready;
  no Brief 013 recording exists yet.
* **Degradations** (`fps20`, `fps15`, `drop10`) are *synthetic* changes to those recordings:
  frames dropped to 20 / 15 fps, or 10 % of frames dropped at random. They test robustness. They
  are not physical recordings at those rates.
* **Profiles:** `default` = shipped settings. `personal` = the Director's saved Quick
  Calibration from the failure sessions (up 0.79 palms, down 0.5 palms, minimum speed
  1.2 palms/s).
* Columns: `correct/expected` gestures in the prompted direction (capped at the prompt count);
  `wrong` = opposite direction (next instead of back); `extra` = more than prompted (duplicates);
  `neg` = commands during negative activity / seconds of it; `up` / `down` = finger rows
  (`w` = wrong); confirmation time = stroke duration + decision delay, median / p95, in seconds.

## E0 — baseline (0.12.0b1)

| Profile | Data | correct | wrong | extra | neg / s | finger up | finger down | confirm med / p95 |
|---|---|---|---|---|---|---|---|---|
| default | recorded | 65/81 | 1 | 6 | 11 / 249 | 8/8 w0 | 18/18 w0 | 0.258 / 0.800 |
| default | fps20 | 59/81 | 4 | 6 | 13 / 248 | 7/8 w1 | 18/18 w0 | 0.273 / 0.800 |
| default | fps15 | 60/81 | 9 | 5 | 10 / 247 | 4/8 w3 | 15/18 w3 | 0.274 / 0.813 |
| default | drop10 | 61/81 | 5 | 7 | 11 / 249 | 6/8 w2 | 18/18 w0 | 0.273 / 0.784 |
| personal | recorded | 59/81 | **9** | 8 | 13 / 249 | **4/8 w4** | 18/18 w0 | 0.240 / 0.800 |
| personal | fps20 | 53/81 | 10 | 8 | 13 / 248 | 3/8 w5 | 18/18 w0 | 0.273 / 0.673 |
| personal | fps15 | 59/81 | 9 | 7 | 11 / 247 | 4/8 w3 | 15/18 w3 | 0.271 / 0.735 |
| personal | drop10 | 55/81 | 12 | 9 | 13 / 249 | 4/8 w4 | 18/18 w0 | 0.240 / 0.768 |

With the Director's calibration, half of the finger ups became wrong (down) commands. This
reproduces the reported failure on recorded data.

## E1 — partial-stroke return memory (candidate-level return suppression)

Idea: a rejected outward stroke (too short, wrong pose, too long) still opens a motion cycle,
so its natural return is not a command.

| Variant | Result (default, recorded) | Verdict |
|---|---|---|
| **E1** any rejected stroke ≥ 0.5 × distance | 56/81, wrong **7**, up **4/8 w3** (baseline 65, 1, 8/8) | **Rejected: worse.** Trace: a curled wind-up before a real up was remembered, so the real up became its "return". |
| E1 fraction 0.35 | 56/81, wrong 7 | Rejected (same mechanism) |
| E1 fraction 0.65 | 57/81, wrong 7 | Rejected |
| E1 + reversal beyond 0.6 | 60/81, wrong 4 | Rejected (still worse than the baseline) |
| **E1b** + pointing pose held over the stroke | 60/81, wrong 4, up 8/8 | Rejected: still hurt open-hand sweeps (fist / hand rows) |
| **E1c** + finger detector only | 65/81, wrong 1: equal to the baseline on recorded data. fps20: wrong 8 (baseline 4) | Rejected: at 20 fps a partial tail overwrote the memory of a confirmed swipe |
| **E1d** + never overwrite an open cycle | fps20 back to the baseline (59/81, wrong 4) | Kept |
| **E1e** + returns after a partial stroke are followed while moving, not rejected at the threshold; deliberate reversal past the partial start by 1.0 × distance; peak speed condition; TOO_SLOW not a partial code | equal to the baseline on all four default data sets | **Selected** (see E3) |

The full per-variant tables for both profiles and all degradations are in
`reports/b13/lab_E0_E1.json`, `lab_E1b.json` and `lab_E1c.json`.

On these recordings, E1e changes nothing measurable: no recorded segment contains a missed
outward stroke followed by its return. Its effect is shown only by the synthetic tests in
`tests/unit/test_gesture_engine.py` (`_missed_up_then…`). With E1e switched off
(`partial_return = 0.0`), the same synthetic missed-up-then-return **is** recognised as Down,
which reproduces the reported failure. With E1e it is not. A deliberate Down after a missed Up
(190 px) is still recognised.

## E2 — bounds for personal calibration (personal profile)

Idea: the failure came from the calibration making down far easier than up (0.5 vs 0.79
palms) with a low speed floor (1.2 palms/s). Bound what calibration can produce.

| Variant | recorded | fps20 | fps15 | drop10 | Verdict |
|---|---|---|---|---|---|
| E2a floors 0.65 palms / 1.6 palms/s, ratio 1.25 | 62/81 w5 | 58 w6 | 59 w9 | 57 w10 | Partial |
| E2b speed floor 1.6 only | 58 w9 | 53 w10 | 59 w9 | 55 w12 | Rejected: no effect |
| E2c distance floor 0.65 only | 63 w5 | 58 w6 | 59 w9 | 58 w10 | Partial |
| E2d ratio 1.25 only | 63 w5 | 59 w6 | 59 w9 | 60 w8 | Partial |
| E2e floors 0.7 / 1.8, ratio 1.2 | **65 w1** | 59 w4 | 60 w9 | **63 w3** | Rejected **despite good numbers**: a 0.7-palm floor would lock out users whose deliberate swipes are short (a test with 0.65-palm demonstrations failed). This is the "too restrictive calibration" failure of an earlier brief. |
| E2f floors 0.6 / 1.6, ratio 1.2 | 62 w5 | 58 w6 | 59 w9 | 59 w8 | Partial |
| E2g floor 0.5 / 1.5, ratio 1.2 | 62 w5 | 58 w6 | 59 w9 | 59 w8 | Partial |
| E2h floor 0.5 / 1.2, ratio 1.2 | 63 w5 | 58 w6 | 59 w9 | 60 w8 | Partial |
| **E2i floor 0.5 (unchanged) / 1.8, ratio 1.2** | **65 w1** | 59 w4 | 60 w9 | **63 w3** | **Selected**: the same numbers as E2e, with no stricter distance floor |

E2i on the default profile is identical to the baseline (the shipped settings are already
inside the bounds).

## E3 — combination

| Candidate | default recorded | personal recorded | personal fps20 | personal drop10 |
|---|---|---|---|---|
| E3 = E2e + E1c | 65 w1 | 65 w1 | 58 w8 | 63 w3 | Rejected (E1c fps20 regression) |
| E3d = E2e + E1d | 65 w1 | 65 w1 | 59 w4 | 63 w3 | Superseded by E2i |
| **SELECTED Motion 3.0 = E2i + E1e** | 65 w1 | **65 w1** | 59 w4 | **63 w3** | **Shipped in 0.13.0b1** |

## Not run / not possible

* **Higher camera frame rate:** every mode this camera offers delivers about 30 fps.
  DirectShow claims 60 or 120 fps but does not deliver them
  (`reports/b13/camera_modes.json`), so a real 60-fps comparison was not possible on this
  hardware.
* **Alternative hand trackers** (other models or backends): not evaluated with data. A heavier
  hand model would need a changed minimum-hardware requirement and approval (Brief 013 rule).
  The feature study below shows the main limitation is how the hand is tracked during a fast
  flick in these recordings, not the choice of point.
* **Fast flicks at 15 fps** (9 wrong in every variant): unresolved.

## Feature study (finger-first vs whole hand)

From `scripts/motion_features_013.py` (`reports/b13/features.json`): rest jitter compared with
stroke amplitude (in palms) for each tracked point. Higher means a cleaner signal.

| Recording | fingertip | index PIP | index MCP | palm centre | wrist | fingertip − palm (relative) |
|---|---|---|---|---|---|---|
| 054657 (finger, steady) | 51.7 | 29.1 | 26.8 | 33.3 | 18.7 | **104.6** |
| 053533 (finger, noisy) | 10.3 | **14.4** | 13.4 | 12.1 | 12.5 | 4.1 |
| s5_right (fist / hand) | 39 | — | **131** | 107 | — | — |
| s5_left (fist / hand) | about 6 to 8 for every point | | | | | |

The fingertip-relative-to-palm signal is excellent when the finger is tracked steadily (054657).
It is the worst choice when tracking is noisy (053533). For fist and whole-hand strokes, the
knuckle (MCP) and palm points are far cleaner than the fingertip. No single point is best
everywhere, so the engine keeps its per-detector points (finger: fingertip; hand: palm) rather
than switching to one point.
