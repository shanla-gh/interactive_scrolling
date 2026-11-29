# Open-palm Play / Pause (Brief 012, Milestone 82)

## What was wrong

The Director's own sessions (the local statistics database, read from a copy) told the story:
- The open palm already *toggled* in the code.
- The first palm paused (succeeded).
- The following palms meant to resume were **not recognized**:
  - "hand moving", with a measured drift of 0.26–0.28 palms against a 0.25 limit;
  - "released before hold time".

**In numbers:**
- 37 open-palm holds were cancelled with a measured drift, and 34 of them (92 %) were within 0.35 palms.
- 19 of 71 palm attempt clusters were confirmed (not all clusters were deliberate attempts).

To the user this looked like "the palm only pauses".

## Changes

| Area | Change | Evidence / test |
|---|---|---|
| Recognition | The open palm may drift 0.35 palms in 0.3 s (half-heart keeps 0.25) | Director's data above; regression gate: no regression in all five configurations, ordinary-activity events unchanged (11 → 11); `test_slightly_unsteady_palm_is_still_recognized` (failed before) |
| Hold and rearm | Unchanged: one event per presentation; another needs 0.25 s without the pose | `test_held_stop_pose_toggles_exactly_once`, `test_released_and_presented_again_toggles_twice` |
| Tracking loss | A palm that fired stays "waiting for release" across a loss shorter than 1 s; after a longer absence the next palm counts as new | `test_palm_held_through_a_short_tracking_dropout_toggles_once` (**a real defect: it toggled twice before**), `test_palm_shown_again_after_the_hand_left_the_view_toggles_again` |
| Decision | The app decides from the newest known playback state: its own confirmed result, unless the page has reported a newer one (a play / pause counter that starts at the page load time orders them, also across reloads). Unknown state: rejected, never toggled blindly | `test_unknown_playback_state_is_never_toggled_blindly`, `test_second_palm_uses_the_confirmed_result_until_the_page_reports_newer` |
| Command (protocol 4) | `toggle_playback` carries `expect_paused`; the page changes nothing and answers "already paused / playing" when the video is no longer in that state (duplicate, delayed or retried command, or a manual change) | `test_toggle_playback_from_a_stale_state_changes_nothing` |
| Page | Refused while an advertisement plays; refused while the Short loads; never acts on another Short (video id check); duplicate command ids refused | `test_toggle_playback_during_an_advertisement_is_rejected` and existing tests |
| Outcome | The verified resulting state ("paused" / "playing") is reported and shown | browser fixture and real YouTube test |

**Unchanged:**
- The emergency stop, Stop gesture control button and keyboard shortcut are separate from the palm. The palm never switches gesture control off (`test_emergency_disable_blocks_the_palm_and_is_separate_from_it`).
- Gesture Test mode never toggles (`test_gesture_test_mode_never_toggles`).
- In Doomscroll Together the guest needs shared control (`test_guest_with_shared_control_toggles_and_without_it_is_refused`). Simultaneous palms of both players toggle once (`test_simultaneous_palms_of_host_and_guest_toggle_once`), thanks to the shared cooldown and one action at a time.
- The default mappings are unchanged: swipes, half-heart → like, palm → Play / Pause.

**The extension must be reloaded** (0.6.0, protocol 4). An older extension ignores `expect_paused`. It still toggles from the real state on the page, but without protection against duplicates.

## The 15 required cases (CP 82.6)

| # | Case | Test |
|---|---|---|
| 1 | Playing → paused | `test_toggle_playback_pauses_then_resumes` (fixture), real YouTube test |
| 2 | Paused → playing | same |
| 3 | Palm held for long | `test_held_stop_pose_toggles_exactly_once` |
| 4 | Release, second palm | `test_released_and_presented_again_toggles_twice` |
| 5 | Tracking loss while open | `test_palm_held_through_a_short_tracking_dropout_toggles_once` |
| 6 | No eligible video | existing "no active video" / "no Shorts tab" tests |
| 7 | Unknown state | `test_unknown_playback_state_is_never_toggled_blindly` |
| 8 | Delayed acknowledgement | `test_second_palm_uses_the_confirmed_result_until_the_page_reports_newer` |
| 9 | Duplicate command | `test_toggle_playback_from_a_stale_state_changes_nothing` |
| 10 | Navigation during a pending action | the page's video id check (`test_command_for_a_different_short_is_rejected_by_the_extension`) |
| 11 | Guest authorized | `test_guest_with_shared_control_toggles_and_without_it_is_refused` |
| 12 | Guest unauthorized | same |
| 13 | Simultaneous Co-op | `test_simultaneous_palms_of_host_and_guest_toggle_once` |
| 14 | Emergency disable | `test_emergency_disable_blocks_the_palm_and_is_separate_from_it` |
| 15 | Gesture Test Mode | `test_gesture_test_mode_never_toggles` |

**Not verified:**
- the palm's recall for the Director's own hand after the change (needs a short session);
- the 3 labelled open-palm segments of the old gesture recordings are still not recognized, because the hand is mostly not classified as an open palm there (tracking, not the rule).
