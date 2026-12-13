# RGB hand visual feedback (Brief 016A, M162) — approved product feature

## What the user sees

The hand overlay (Studio video and Broadcast overlay) changes colour each time an action is
**confirmed** — for example, the next Short really appeared. Recognition alone never changes
it, so the colour is evidence that something happened.

| Event | Colour |
|---|---|
| action confirmed (`SUCCEEDED`) | steps to the next palette colour (short fade; instant under Reduced Motion) |
| recognised but refused, failed, unknown, no change, nothing mapped | unchanged |
| Gesture Test: recognised, deliberately not executed | unchanged; **bones dashed** for the visual cooldown (a test never looks like a real action) |
| a friend's (guest) gesture | unchanged (not this person's hand) |
| the same acknowledgement delivered twice | one change |

Modes (Settings → Appearance → Visual effects → Hand colour feedback):

* **Unified RGB** (default): both hands share one colour;
* **Split**: each hand steps through the palette on its own acknowledgements (left starts
  half-way through the palette, so the two hands differ);
* **Static**: the skeleton colour of "Skeleton style" (by hand, or a chosen colour); never changes.

Custom palette: 2–12 `#rrggbb` colours, comma-separated, with a "Default" button and swatches.
Default palette: `#ff4d5e, #3dff9a, #4d8dff, #ffb547, #c06bff, #2de2f2`. A skeleton colour chosen
before 0.16 is respected: those settings start in Static mode (migration, tested).

## Rules

* **Visual cooldown**: 475 ms by default (450–1500), on the monotonic clock. An acknowledgement
  inside it is **dropped, not queued**: no delayed colour changes after the hand stopped.
* **Visual only**: the recognition and action cooldowns do not read it (it lives in
  `visualization/hand_feedback.py`, Qt-free, called on the UI thread from the action records).
* **No strobing**: at most about two changes per second (WCAG 2.3.1 allows at most three
  flashes per second); tested with a success every 50 ms for 5 s.
* **Reduced Motion** (Windows "Animation effects" off): no fade.
* One feedback state for every view of the hands.

## Verification

* `tests/unit/test_hand_feedback.py` (15): only `SUCCEEDED` changes the colour; duplicates and
  guests ignored; cooldown drops without queueing; boundary on the monotonic clock; strobe
  limit; Gesture Test distinguished; split, unified, static; fade vs Reduced Motion; custom
  palette and validation; settings round trip; migration of a chosen colour; **the overlay
  renderer draws the feedback colour** (pixels checked).
* `tests/integration/test_hand_feedback_ui.py` (3): both views share the state; a confirmed
  action changes the colour and a test does not; the settings section applies, rejects an
  invalid palette with a message, and disables palette and cooldown in Static mode.
* Combined workload (replay camera, real window and tracker, `benchmark_combined_0152.py
  --replay`): 48 colour changes driven at 2 per second with effects and Diagnostics open;
  processing stayed at 30 fps.

## Rendering cost (`scripts/bench_hand_feedback_016.py`)

Offscreen QPainter, 640×480, one pointing hand with every default layer, 5 000 paints per case,
cases interleaved:

| | median | p95 |
|---|---|---|
| static colour (no feedback) | 483 µs | 849 µs |
| feedback, at rest | 483 µs | 693 µs |
| feedback, mid-fade | 493 µs | 626 µs |

No measurable overhead. (A first, non-interleaved run showed +90 µs; it was an ordering effect
and disappeared when the cases were interleaved.)

## Screenshots (local, not committed)

`screenshots/brief016a/rgb_hand_feedback_states.png` (synthetic hand: start, after a confirmed
action, after a refused action, Gesture Test, Split) and
`settings_hand_colour_feedback_crop.png` (the settings section).

## Not verified

Human perception: whether the colour change is noticed without being distracting, and whether
the dashed Gesture Test bones are understood, needs the Director.
