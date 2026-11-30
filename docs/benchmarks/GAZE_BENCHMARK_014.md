# Gaze benchmark — Brief 014

## New data

**No new gaze recording exists.** The Director's new recordings in Brief 014 are hand-gesture
sessions (landmarks of the hands, no face or gaze targets). The gaze material remains the four
recordings of 29 Nov 2026: three protocol-1 sessions (Brief 012) and one protocol-2 session
(`gaze_20261129_183220_20db8e`, Brief 013). All are development data. The protocol-2 session
was used to choose the eye-disagreement gate.

## Reproduction of the Brief 013 result (same recording, same code path)

| Setting | Fixation median | Vertical thirds | 3 × 3 | Coverage (evaluation) |
|---|---|---|---|---|
| Brief 011 physical ray | 426.3 px | 0/8 | 0/8 | 1.0 |
| Engine 2.0, gate 0.18 (method only) | 112.3 px | 7/8 | 6/8 | 1.0 |
| Engine 2.0, gate 0.25 (method + threshold, shipped) | 113.2 px | 7/8 | 5/8 | 1.0 |

The method (per-axis model with the eye details) produces the improvement from 426 to 112 px.
The gate change does not change the error. It recovers the observations inside the Short that
the 0.18 gate rejected (21 %), at the same coverage on the evaluation dots. Reproduced with
`scripts/gaze_lookaway_014.py` (margin 0.5 = the shipped setting: 112.3 px, coverage 1.0).

## Selected estimator

Unchanged: Engine 2.0 (per-axis ridge model, inputs chosen per user at calibration; the eye
details carry the vertical signal). No new estimator was evaluated: there is no new labelled
data, and evaluating further candidates on the one development recording would only increase
overfitting.

## Look-away

See `GAZE_LOOK_AWAY_ANALYSIS_014.md`. A narrower calibrated-range margin (0.25) reduces
false visibility from 26 % to 16 % without losing evaluation coverage. It is not adopted
without a held-out recording.

## Normal Mode (CP 109.6)

The Brief 013 browser mapping is unchanged, and its tests pass: half-screen at 125 % scaling,
browser zoom, the active-window rule, and the real-browser geometry report. Left and right
halves, maximized, window resizing and Broadcast Mode follow from the same geometry rule; no
separate physical test was possible without the Director.

## Public availability

**Keep gaze hidden in public builds** (`build.ps1 -PublicBuild`; the packaged self-test
reports it). Accuracy has not been established on independent data, and the point is shown
during 26 % of look-away time.
