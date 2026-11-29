# Integration Audit 012 (final product experience - Brief 010)

Dates: 2026-11-28 to 2026-11-29. Scope: the whole application after the cinema workspace, the
three themes, Unified Settings, the gesture feedback block, the diagnostics console, the gaze
accuracy check and extension 0.5.1. The motion engine is unchanged from 0.9.0b1.

| Verdict | |
|---|---|
| Technical verification | **passed**. Full suite: 849 passed, 0 failed, 6 skipped in the two final runs (exit 0), and 848 passed in the run before the last fix. The 6 skipped are the opt-in hardware and real-YouTube tests, run separately: hardware 5/5, real YouTube 20/20. Gate: no regression in all five configurations. Packaged 0.10.0b1 self-test PASS. Lint and formatting clean (exit codes checked directly, no pipes) |
| Long sessions | **partly verified**: a 60-minute Studio + live preview run had no stalls; the five other endurance scenarios did not run (stopped for low system memory, not restarted without approval) |
| Not verified | final UI acceptance by the Director, real gaze accuracy, independent recognition data, real-person segmentation quality, two computers, OBS Window Capture (Windows 10 method), Chrome, a second monitor, 2560 × 1440, high-fps cameras |
| Director validation | **pending** (`docs/milestones/BRIEF_010_VALIDATION.md`) |

## Areas reviewed

| Area | Check | Evidence |
|---|---|---|
| Cinema workspace, responsive layout | 7 scaling / size configurations rendered and inspected; 5 review passes; minimum window 860 × 480 | UI_VALIDATION_010.md, screenshots |
| Resizable regions, persistence | splitter widths saved and restored after restart; responsive defaults | `test_panel_state_and_widths_survive_a_restart` |
| Expandable session panel | collapse keeps Together and the preview running; strip shows state | `test_session_panel_collapses_without_ending_the_session`, `test_collapsed_strip_shows_an_active_session` |
| Focus View | safety controls stay; remembered; restore | `test_focus_view_keeps_safety_controls_and_is_remembered` |
| Black, White, Gray | complete token sets; contrast ≥ 4.5:1 for readable text; no stray colours | `test_theme.py` (48 tests) |
| Runtime theme switching | about 40 ms; touches nothing else | `test_runtime_theme_switch_touches_nothing_else`, timing in THEMES.md |
| Theme persistence, migration | saved theme at start; 0.9.0b1 files -> Black | `test_saved_theme_is_applied_at_start`, `test_brief_009_settings_migrate_to_the_cinema_workspace` |
| Unified Settings | 11 pages; one store; validation; quick controls open the right page | SETTINGS.md, `test_every_settings_page_opens` and related tests |
| Configuration integrity | invalid values fall back individually; round trip | `test_invalid_workspace_values_fall_back_to_defaults`, `test_workspace_settings_round_trip` |
| Gesture controls, feedback | outcome only after verification | `test_feedback_waits_for_the_browser_before_success`, `test_control_ui.py` |
| Emergency disable | always visible (pinned), Esc, global shortcut, tray; independent of face and eye features | `test_emergency_stop_is_fully_visible_in_the_smallest_window`, existing tests |
| Motion recognition, frame buffer | engine unchanged (`git diff 75262d9`); gate clean; 0 frames dropped in 60 min | GESTURE_BENCHMARK_010.md |
| Optional model scheduling | face worker only while a face feature or the gaze check needs it | code review, `test_gaze_check.py` |
| Live YouTube preview, browser permissions | unchanged architecture; preview stays Shorts-only; tab capture only after the user's popup click | browser fixture 210/210; real preview capture |
| Browser action verification | first-navigation failure fixed; no retry, so no duplicates | real YouTube 20/20 |
| Passive gaze overlay, eye calibration, eye analytics | passive only; accuracy check fits and scores on separate points; aggregates only | EYE_TRACKING.md, `test_gaze_check.py`, `test_evaluation_scripts.py` |
| Clown, transparent background | unchanged effect code; settings moved to pages | renders, `test_clown_controls_apply_to_the_effect`, Broadcast tests |
| Broadcast, Background Mode | overlay Settings -> Broadcast page; tray; mode consistency | `test_mode_consistency.py`, `test_ui_modes.py` |
| Doomscroll Together | regression suites; loopback host/guest screenshots; name and port preferences | `test_coop*.py`, `test_together_preferences_prefill_the_host_dialog` |
| Doomscroll Wrapped, report | dialogs themed; export unchanged | screenshots 12–13 |
| Diagnostics | Camera and Eye tracking tabs; no hidden refresh; copy redacts codes and tokens | `test_collapsed_console_skips_detail_panel_updates`, existing diagnostics tests |
| Privacy | no new stored personal data; gaze check keeps aggregates; recordings and screenshots local | code review |
| Long-session reliability | stall instrumentation, run A | PERFORMANCE_010.md |
| Shutdown | workers stop; 0.32 s after 60 min | run A |
| Packaging | 0.10.0b1 built; self-test PASS in a fresh folder | RELEASE.md |

## Defects found and fixed

| Defect | Severity | Fix / test |
|---|---|---|
| Real YouTube: the first navigation after the Shorts page loaded was ignored (25/32 runs passed) | High (reliability) | extension 0.5.1 waits for the first Short to play, once, bounded; 20/20 |
| Theme switching blocked the UI for 373–386 ms | Medium (responsiveness) | per-window styling, 37–48 ms |
| Gesture feedback block never showed the record | Medium (feedback) | records passed through; test |
| Emergency stop could scroll partly out of view on short windows | Medium (safety visibility) | pinned below the scroll area; test |
| Text below 4.5:1 contrast in White and Gray, faint hints | Medium (accessibility) | tokens adjusted; contrast test |
| Gesture history and Practice used neon overlay colours on light surfaces | Low | theme tokens |
| Clipping at 1366 × 768 / 150 % (console summary, status line, Short overlap, letterbox) | Low | responsive widths, priority summary, elision, lower minimums |
| Settings page texts overstated support (OBS Window Capture, Chrome) or were imprecise (guest emergency stop) | Low (honesty) | corrected to the verified facts |

## Rejected after experimentation

* **Application-wide stylesheet** for themes: rejected (stall).
* **Partial-stroke return suppression** at low frame rates: no effect at 0.6 and 0.75; the 0.5
  setting regressed and 0.4 lost a reversal. Reverted.
* **Panel animation:** not implemented. It would rescale both media views on every frame, and
  the brief prefers stable immediate transitions.

## Development failures

* **Endurance runs B–F:** stopped by the environment for low memory. Not restarted without
  approval.
* **First mode benchmark (75 s):** contaminated by concurrent gate experiments. Discarded and
  re-run on a quiet machine.
* **One build attempt:** failed in the shell host (`SetConsoleWindowTitle`, no console).
  Rebuilt through PowerShell: PASS.
* **Shell edits:** a few edits made with shell heredocs turned `\n` escapes into real
  newlines; caught by lint and fixed before any commit.

## Open risks

| Severity | Risk |
|---|---|
| High (verification) | Final UI not yet accepted by the Director; no independent recognition data; gaze accuracy unmeasured |
| Medium | Long-session stalls: probable harness cause, not confirmed; Broadcast, Background and eye-tracking endurance not re-run |
| Medium | 15 fps wrong-direction events unchanged (cause narrowed, not fixed) |
| Medium | False positives unchanged (11 / 249 s any shape, 6 finger only, development data) |
| Low | Two-computer Co-op, OBS Window Capture (Windows 10 method), Chrome, multiple monitors, 2560 × 1440 untested |
| Low | Packaged build unsigned |
