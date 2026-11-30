# Independent motion evaluation — H013-01 (Brief 014, CP 104.2 / 108.4)

## Protocol (followed)

1. **Inventory without analysis** (start of Brief 014). File
   `recordings/holdout/holdout_H013-01_s13_right.json`: SHA-256
   `43aef23d3aeef97c45cd147497d493d8f288c1eb792cb611e7283288665296b7`, 9,702,237 bytes,
   8,227 frames, 274.2 s, 30.0 fps, 1280 × 720, right hand, Brief 013 prompts. Only the manifest
   fields were read: no landmarks, segments or outcomes.
2. **Development used only the two other sessions.** No model, threshold, feature, filter,
   calibration or return parameter was chosen with H013-01.
3. **Frozen candidate:** commit `c1f2cf8`, the 0.13 engine with every Brief 014 option off.
   No experiment improved the development data enough to adopt (`MOTION_EXPERIMENTS_014.md`).
4. **Frozen rules:** `scripts/motion_eval_014.py` at the same commit (prompt-based and
   time-aligned scoring). The one-shot mode refuses to run on an uncommitted tree, if the
   recording's checksum changed, or if a result already exists.
5. **Run once:** `python scripts/motion_eval_014.py --final-holdout` →
   `reports/b14/holdout_H013-01.json` (not committed). Profiles fixed in advance: default
   settings, and the Director's saved settings with calibration profile.
6. After the run, **no change was made using it**. H013-01 is now development data for any
   future iteration. A new independent recording is required.

## Results (complete, including failures)

| Metric | Default settings | Director's saved settings | Target |
|---|---|---|---|
| Correct / expected (prompt-based) | **34 / 53 (64 %)** | 33 / 53 | – |
| Up | 14 / 25 (56 %; 95 % CI 37–73 %) | 12 / 25 | ≥ 95 % |
| Down | 14 / 20 (70 %; CI 48–85 %) | 15 / 20 | ≥ 95 % |
| Left | 2 / 4 | 2 / 4 | ≥ 95 % |
| Right | 4 / 4 (CI 51–100 %) | 4 / 4 | ≥ 95 % |
| Precision up / down / left / right | 0.88 / 0.82 / 1.0 / 0.57 | 0.86 / 0.68 / 1.0 / 0.57 | ≥ 95 % |
| Wrong direction | **6** | 10 | 0 |
| Duplicates, prompt-based / true (time-aligned) | 2 / **0** | 2 / 0 | 0 |
| Recognitions in negative activity | **0 in 75 s** | 0 in 75 s | 0 in ≥ 30 min |
| Physical strokes recognized (time-aligned recall) | 26 / 61 (43 %) | 26 / 61 | – |
| Stroke duration median / p95 | 0.161 / 0.288 s | 0.161 / 0.287 s | – |
| Decision delay median / p95 / max | 0 / **0.59** / 0.67 s | 0 / 0.59 / 0.67 s | p95 < 0.2 s |
| Stop pose | 3 / 3 | 3 / 3 | – |
| Half-heart | 1 / 4 | 2 / 4 | – |

Per segment (default): up with return 5/5 (+1 extra), down with return 4/5, **flick up 3/5
(1 wrong)**, flick down 5/5, slow up 3/3, **whole-hand up 0/4, whole-hand down 0/4**, **left 2/4
(3 wrong)**, right 4/4, up-then-down 3/4, **rhythmic up 1/6 (2 wrong)**, rhythmic down 4/4.

## Conclusion

On this independent recording **none of the CP 108.3 targets is met** except zero true
duplicates and zero false recognitions, and the latter rests on only 75 s of negative activity.
The failures have the same mechanisms as on the development data:
* rhythmic scrolling locked in the wrong phase;
* a missed first Left whose return fired Right;
* whole-hand swipes with an open palm excluded;
* the Down decision waiting for the finger to recover.

The sample is small (53 prompted gestures, 61 physical strokes, 4 left and 4 right), so even
the passing cells carry wide uncertainty (4/4 is consistent with a true rate of 51 %).
