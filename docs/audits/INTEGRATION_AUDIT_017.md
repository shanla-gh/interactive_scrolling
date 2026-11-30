# Integration Audit 017 (Product & Design Evolution I - Brief 015)

Date: 2026-11-30. Scope: the whole application at 0.15.0b1.

| Verdict | |
|---|---|
| Technical verification | Full suite (all but hardware), final code, three runs: **1043 passed / 1 failed / 1 skipped**, then **1044 passed / 0 failed / 1 skipped** twice (the failure: the pre-existing intermittent `test_the_page_reports_where_the_short_is_on_the_screen`, below). The three runs before the last test-only change: 1044 passed, 0 failed, 1 skipped each. Skipped: the opt-in real-YouTube test (`--live-youtube`), run separately and passing. Hardware (real webcam): 5/5. Real YouTube (opt-in live test incl. playback speed): pass. Browser end-to-end (Edge + extension): 26 tests; 26/26 in two of three runs of the directory, see intermittent failures. Regression gate: no regression ×5 (byte-identical). Packaged self-test: PASS with an empty data folder (three models verified, hand / segmentation / face inference, TLS certificate, settings and statistics created); the packaged executable also starts its voice process (`--voice-host`: page ready after 2.1 s, no microphone, clean exit). Lint and formatting clean |
| Recognition | **unchanged and frozen** (no change in gestures/, motion/, gaze/, vision/ since Brief 014) |
| Research lab | built and verified with synthetic and historical data; no person recorded |
| Voice | implemented; verified on one computer with synthetic audio; not validated on two computers |
| Session security | preserved; voice added under the same envelope and rules |
| Shared Feed | speed and ownership added; **application identity still missing (blocked on the Director)** |
| UI 2.0 | partial (search, Diagnostics, Reduced Motion, audit, review); redesign not done |
| Director validation | pending (`docs/milestones/BRIEF_015_VALIDATION.md`) |

## Areas reviewed

| Area | Result | Evidence |
|---|---|---|
| Preview quality | frames sized to the painted area; no upscaling | VIDEO_QUALITY_015 |
| Player identity | Referer mechanism verified locally; identity blocked | PLAYER_IDENTITY_015, `verify_player_identity_015.py` |
| Research recorder | alignment, drops, torn files, self-stop manifest, non-blocking, blocking import | `tests/unit/test_research_lab.py` |
| Live research recording | consent each time, REC sign, camera-stop, close, dataset role and id | `test_research_live.py` |
| Video import | HEVC VFR timestamps against ffprobe; import as recording | `test_research_video_import.py` |
| Holdout protection | registered and legacy holdouts refused; a spent holdout stays spent; H013-01 refused | unit tests, PowerShell runs |
| Data collection guide | 28 cards with 25 fields; every command form run in PowerShell (synthetic substitution stated) | DIRECTOR_DATA_COLLECTION_GUIDE_016 |
| Voice | consent gate, encryption, mute, revocation, devices, session relay, flood, two controllers end to end | `test_voice*.py`, `test_coop_voice.py`, VOICE_ARCHITECTURE_015 |
| Playback speed | browser tests (file-media fixture), real YouTube, window logic | `test_extension_end_to_end.py`, `tests/live`, `test_playback_speed_ui.py` |
| Shared Feed speed / owner | parse, defaults, refusal, immediate send | `test_coop_feed_rate.py` |
| Settings search / Diagnostics / Reduced Motion / accessibility | tested; audit via the Qt accessibility interface | `test_settings_search.py`, `test_diagnostics_tabs.py`, `test_theme.py` |
| Combined performance | gesture latency unchanged with voice and with research recording; no drops | PERFORMANCE_015 |
| Pipeline change | one observer hook (`add_processed_tap`) after recognition; a failing observer cannot break the loop | `test_pipeline.py` |
| Packaging | `dist\InteractiveScrolling-0.15.0b1-windows-x64.zip`, 164.7 MB (383 MB unpacked), extension 0.6.3 inside; unsigned; no clean-machine test | `reports/b15/build.log` |

## Defects found and fixed

| Defect | Found by | Fix |
|---|---|---|
| A research recording whose writer stopped by itself (low disk space, write error) never got its manifest | review while adding the live session | `stop()` writes the manifest exactly once in every case; test |
| A blocking import submit could wait forever on a stopped writer | review | waits in steps and gives up when the writer is gone; test |
| The session's own `seq` field would have overwritten the voice part number | review during implementation (before any test) | the voice part number is `vseq`; test |
| Voice status reports in flight after the friend left overwrote the "friend left" message | end-to-end voice test | state changes only on transitions; stale "connected" ignored after leaving |
| Chromium hides local addresses behind mDNS names until a page has microphone permission: a receive-only call over a VPN would not connect | review of the VPN path | the voice process uses real host candidates (sent only to the approved friend) |
| The voice probe's first measurements were invalid (promises returned `{}`; the fake device only beeps; noise suppression treated the test tone as noise) | inspecting the numbers | call/result pattern, continuous tone, unprocessed tone for timing |
| The research analysis counted a command during a natural return as a wrong direction | unit test | labelled returns and activity claim their events first |
| Dataset registration errors could stop the recording script after a recording | review | caught and reported; the recording is kept |
| The pytest temp path containing "holdout" made everything a holdout | unit test | holdout detection by the recording's own name, its parent folder or the dataset role |
| The test fixture's live stream ignores playback rates (as browsers do for streams) | browser test | a file-media mode in the fixture |
| Real YouTube resets the speed on every new Short | live test | the window re-applies the chosen speed once per new Short |
| The Diagnostics strip clipped its text at every display scale | multi-DPI review | re-fit after style and font changes |
| The extension setup steps appeared twice on Settings › Browser | visual review | shown once |
| Two Settings controls had no accessible name | accessibility audit | named |
| The research storage estimate was 2.4× too low (120 vs 286 MB/min) | camera benchmark | 300 MB/min in the preflight |

## Intermittent failures (reported even though reruns pass)

* **Browser tab and window tests** (`tests/browser/test_extension_end_to_end.py`):
  `test_the_page_reports_where_the_short_is_on_the_screen` and
  `test_tab_navigation_leaves_and_returns_to_shorts` fail intermittently with "no YouTube
  Shorts tab is active in the browser". This is **pre-existing**: on the commit before
  Brief 015's browser changes, 2 of 4 runs of the browser directory failed the same way.
  The cause is the module's shared browser, in which the window tests leave another tab or
  window in front. It happened in 1 of the 3 final full runs and 1 of 3 browser-directory
  runs. **Not fixed.** Brief 015.2 should give the window tests their own browser, as was
  done for the speed test.
* **The new playback-speed browser test** depended on test order in the shared browser (it
  failed in every browser-directory run while passing alone). It now has its own module and
  browser, and passes in every run.

## Open risks

1. Motion engine below targets (unchanged by design in this brief); its evolution needs the
   Director's data first.
2. No application identity in the Shared Feed player (RMF); the Director must decide on a
   certificate.
3. Voice is unvalidated with people: latency, echo, firewall prompts and Wi-Fi.
4. UI 2.0 is unfinished; Briefs 016–017 would otherwise build on a layout that is about to
   change.
5. Research recordings are about 17 GB per hour; drive C: has about 20 GB. The tools
   refuse unsafe recordings, and the guide sends everything to E:.
6. The effect of MJPG quality-95 recording on tracking accuracy is unmeasured; it is the
   first Brief 016 check.
7. Offline gaze replay from research recordings is not built.
8. The installer is unsigned; no clean-machine test was run.
