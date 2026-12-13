# CVE 1.0 migration (Brief 016A, M153.5)

## Principle

The engine wraps the existing pipeline and workers; it does not replace them. Every step was
behaviour-preserving and was verified before the next:

| Step | Change | Verification |
|---|---|---|
| 1 | `cve/camera_truth.py` added; the capture loop calls `observe()`; frames carry `repeat` | 10 unit tests; integration test with a repeating camera (frames marked **and** still processed) |
| 2 | `cve/hand_stage.py`: the processing loop's inference-input and motion steps moved behind `HandStage`; replay uses it too | full suite; gate x5 no regression; `test_cve_hand_stage.py` (downscale, timestamps, settings reach the analyzer in both paths; added at the end of the brief) |
| 3 | `cve/engine.py`: the main window builds `ComputerVisionEngine`, which builds the same `VisionPipeline` and `AuxiliaryWorker`s | full suite 1105 passed; gate x5 no regression |
| 4 | features switch modules through `set_consumer` instead of `set_enabled` | regression test for the overriding owners |
| 5 | Diagnostics read `cve.modules()` and the frame truth | unit and regression tests |

## Compatibility kept

* `window.pipeline`, `window.segmenter` and `window.face_worker` still exist (they are the
  engine's objects), so existing code and tests keep working.
* `VisionPipeline`'s constructor and public methods are unchanged; the benchmark script that
  measures both versions uses only APIs that exist in both.
* Recording formats: research frames gain one field (`repeat`); older readers ignore it, and
  the 016A readers treat a missing field as "not a repeat".
* Settings: three new appearance fields (RGB feedback), each with a default; a skeleton colour
  chosen before 0.16 is kept (the hand colour mode starts as Static).

## Rollback

Each step is its own commit (`0910c5e` CVE foundation; later commits are additive). Reverting
`0910c5e` restores the previous composition; nothing persisted depends on the engine (the only
stored addition is the optional `repeat` field). No data migration is needed in either
direction.

## Verification at the end of the brief

Full suite, gate in all five configurations, legacy-vs-unified benchmark and the combined
workload: `BRIEF_016A_VALIDATION.md`.
