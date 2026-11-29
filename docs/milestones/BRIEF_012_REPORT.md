# Engineering Brief 012: report

Gaze Engine 2.0, Doomscroll Studio foundation and playback control. Version 0.12.0b1 (beta,
not released). Start: `6bdbf9e` (0.11.0b1). Status labels: **implemented**, **automatically
verified**, **real-recording verified**, **independently evaluated** (the untouched session),
**human verification pending**, **hardware verification pending**, **experimental**,
**blocked**, **rejected**, **unresolved**.

## 1. Executive summary

**Gaze.** The Brief 011 gaze was measured on the Director's three labelled recordings and was poor:
- fixation error 202 / 246 / 477 px;
- the right ninth of the screen 8–33 % of the time.

The cause:
- vertical gaze was read against the eyelids, which follow the eye;
- the first calibration dot was not looked at;
- head terms did not generalize.

**Gaze Engine 2.0** (a per-axis calibrated model, a calibrated-range check, a blink hold-off, One Euro filtering) and Calibration 2.0 (lead-in, 13 shuffled dots, measured feedback, accuracy map) give:
- fixation error **−19 / −34 / −45 %**, the last on the untouched session;
- vertical error −27 to −49 %.

The vertical-third and ninth targets (90 / 85 %) are **not met** (17–42 %). A second gaze run with the new eye-detail inputs is needed.

**Open palm.** The Director's own logs showed that resume palms were cancelled for small drift. The palm now resumes reliably and toggles from the real state:
- browser fixture;
- real YouTube 12 / 12;
- 15 required cases.

**Doomscroll Studio.**
- **Exists:** the approved layout and opt-in mutual webcam sharing (VPN or same computer). Verified between two processes on one computer.
- **Blocked:** the integrated Shared Feed, by YouTube's terms on retransmission.

**Theme.** The sliding Black – Gray – White toggle replaces the segmented buttons.

**Motion engine.** Unchanged except the open palm's drift tolerance; the gate is clean.

## 2. Starting state

- `6bdbf9e`, 0.11.0b1.
- 899 passed, 6 skipped. Gate clean. Real YouTube 18 / 21. CI green.
- Brief 011 gaze accuracy for people: unmeasured.

## 3. Milestone tracker

| Milestone | Status |
|---|---|
| M78 Real gaze data audit | done: inventory, baseline, splits, failure taxonomy |
| M79 Gaze Engine 2.0 | done: 11 estimators, 10 filters, gate sweep; real-recording verified; independently evaluated once |
| M80 Calibration 2.0 | done: implemented and automatically verified; proxy evaluation inconclusive; human verification pending |
| M81 Visualization 2.0 | mapping unchanged and verified; trail defect fixed; heatmap blur from the measured error |
| M82 Open-palm toggle | done: automatically verified; real YouTube verified; human verification pending |
| M83 Studio architecture | done: modules separated, failure isolation tested |
| M84 Studio UI | done: implemented, automatically verified, synthetic screenshots; Director acceptance pending |
| M85 Webcam media | done on one computer (two processes); two computers pending |
| M86 Shared Feed | **blocked** (platform terms); fallback kept |
| M87 Multiplayer gaze 2.0 | Lite preserved; symmetric gaze **not implemented** (depends on M86); experimental |
| M88 Sliding toggles | done (theme); Doomscroll / Watch component prepared, not shown |
| M89 Watch Studio / Dual Feed | rules as tested functions; architecture documents |
| M90 Performance and reliability | gate clean; mode benchmark incl. Studio; browser failures investigated and fixed in the test; B–F blocked; storage protections; package and self-test |

## 4. Director recording inventory

Three recordings in `recordings/gaze/`, recorded 2026-11-29 16:16–16:20:

| Session | Note | Length | Rate | Labelled observations |
|---|---|---|---|---|
| `4ab118` | normal lighting, normal viewing distance | 73 s | 32 / s | 2,064 |
| `196c58` | head movement, normal lighting | 73 s | 32 / s | 2,074 |
| `4a475a` | different viewing distance | 73 s | 32 / s | 2,076 |

- **Common setup:** screen 1536 × 864 at 125 %; camera 640 × 480.
- **Also used:**
  - the Director's saved in-app calibration result (Brief 011): 202 px, 33 % right ninth;
  - the local statistics database (read from a copy), for the palm (§25).

## 5. Usable ground truth

- **Labelled dots:** calibration (9 plus sweep), 12 evaluation dots, 4 corners, transitions, head moving, blinks, return, far, near.
- **Missing:**
  - targets inside a Short;
  - low light;
  - a second person;
  - eye images or landmarks (only derived numbers were recorded).

## 6. Dataset separation

- By session: two development sessions and one untouched session, run once at the end.
- Within a session, calibration fits and the other passes score. Adjacent frames are never split.

## 7. Brief 011 real-data baseline

| Session | Fixation error | Left-right / up-down | Right third / ninth |
|---|---|---|---|
| normal | 202 px | 48 / 191 | 2 / 12, 2 / 12 |
| head movement | 246 px | 46 / 186 | 5 / 12, 4 / 12 |
| distance | 477 px | 204 / 407 | 5 / 12, 1 / 12 |

- Coverage 100 %. Corners 420–640 px.
- The simulation had predicted 116–157 px.

## 8. Failure mechanisms

1. The vertical offset was measured against the lids: range 0.03 eye widths over the full screen height, correlation −0.06.
2. The first calibration dot was not looked at: the instruction line was being read.
3. Posture changed during calibration (face scale 0.078–0.124).
4. Learned head terms did not generalize.
5. Partly closed eyes read as "looking down" once openness is used.

**Ruled out:** mirroring, DPI, viewport, and quality-gate strictness (coverage 100 %; a threshold sweep changed nothing).

## 9. Evaluated algorithms

- A0 / A1 / B0: the Brief 011 models.
- B1–B5: per-axis ridge variants.
- C: radial-basis kernel ridge.
- D: physical ray plus a ridge correction.
- E: nearest-dot region model.
- F: pretrained appearance model, investigated and not runnable on the data.
- Filters: none, the Brief 011 fixation filter, two other fixation variants, EMA, median, One Euro (2), Kalman and confirmed One Euro (2).

## 10. Selected architecture

`gaze/axis_model.py`:
- **Horizontal:** ridge on the right and left iris offsets.
- **Vertical:** ridge on openness and the lid offset.
- **Richer sets:** used only when every calibration sample has the eye details and the error improves by more than 15 %.
- **Also:** the calibrated-range check, a 0.2 s blink hold-off, One Euro (0.6 Hz, beta 0.01) and the viewing-position hint.

## 11. Rejected approaches

- Physical ray, affine models, learned head terms, the kernel mapping, the region model.
- Automatic dot rejection, the blink-onset detector, Kalman, median, EMA, the fixation filter and confirmed One Euro.
- A pretrained appearance model.

## 12. Horizontal accuracy

- 48 → 56, 46 → 63, 204 → 150 px.
- Slightly worse on the development sessions and better on the untouched one.

## 13. Vertical accuracy

- 191 → 121, 186 → 135, 407 → 207 px (−37 / −27 / −49 %).
- Estimates are compressed toward the middle (screenshot 12).

## 14. Head-pose compensation

- **Head moving, eyes fixed:** 45 → 37, 318 → 208, 526 → 92 px. Large movements now mostly hide the point (44–100 % shown).
- **Learned compensation** was rejected on the evidence. Unresolved.

## 15. Calibration improvements

- A lead-in and a corner counter (against the first-dot failure).
- 13 shuffled dots.
- Feedback: head movement, lighting, placement, insufficient samples.
- An accuracy map with per-axis errors, bias direction, thirds, jitter and drift.
- A viewing-position hint.
- The proxy comparison of layouts was inconclusive (better in 2 of 3 sessions).

## 16. Filtering improvements

One Euro replaces the fixation filter. Added delay: 65–80 ms → 0 ms. Jitter is similar.

## 17. Stationary jitter

RMS of the shown point on held dots: 28 / 11 / 27 px with Engine 2.0, against 31 / 23 / 24 px with the Brief 011 filter.

## 18. Transition latency

- From the dot jump to the shown point passing the midpoint: 0.36 / 0.39 / 0.36 s. This includes the eye's reaction and the camera.
- The filter's share is 0 ms.
- Below 150 ms end-to-end cannot be separated from human reaction time in these recordings.

## 19. Tracking coverage

- **Evaluation passes:** 100 / 100 / 99.7 %.
- **Corners:** 80 / 100 / 98 %. Points outside the calibrated range are hidden.
- **Blinks:** 57 / 18 / 3 % shown.
- **Looking away:** 54 / 57 / 23 % shown. Lower is better here.

## 20. Drift

Cross-session use of a calibration: 272 and 156 px (Brief 011: 243 and 186). Recalibrate per sitting; the app now says when the viewing position changed.

## 21. Real-data before / after

Fixation error 202 → 164, 246 → 163, 477 → 261 px. The live engine's shown point on the evaluation pass: 222 → 160, 255 → 179, 460 → 268 px.

## 22. Independent evaluation

**The untouched session**, run once with the final configuration:
- error 477 → 261 px (−45 %);
- left-right 204 → 150, up-down 407 → 207;
- **right third 5 / 12 → 2 / 12**, right ninth 1 → 2 of 12;
- error / Short 0.69 → 0.36.

Not a different person.

## 23. Gaze visualization

- The marker's uncertainty disc uses the measured error.
- Points outside the calibrated range are hidden, never clamped into the video.
- The trail never continues onto another Short (defect fixed).
- The diagnostics show the viewing-position hint.

## 24. Heatmap

- The 27 × 48 grid is kept. Its blur comes from the measured video-relative error (0.2–0.36 of the Short in real data), so the map is broad, honestly.
- Resolution was not increased.
- It shows estimated viewing positions, never attention or interest.

## 25. Open-palm toggle

**Diagnosis (the Director's statistics).** 19 confirmations in 71 palm clusters; 37 drift cancellations, 34 of them within 0.35 palms; the resume attempts at 16:26 were cancelled.

**Changes:** a 0.35-palm tolerance, the state-aware toggle (protocol 4) and an advertisement refusal.

## 26. Palm hold and rearming

- One event per presentation.
- Release for 0.25 s to rearm.
- A short tracking loss (< 1 s) no longer re-fires (defect fixed). After a real absence the next palm counts.

## 27. Browser playback verification

- **Fixture:** pause, resume, stale duplicate (no change), manual change, advertisement (screenshot 16).
- **Real YouTube:** pause and resume succeeded in all 12 passing runs (each about 15 ms).

## 28. Doomscroll Studio architecture

Separate modules for session, media, gaze, rules and UI. Media failures are isolated. See DOOMSCROLL_STUDIO.md.

## 29. New multiplayer UI

- The approved layout: you, shared Short, friend; activity bar; diagnostics.
- One header, collapsible panels, three themes (screenshots 17–23).

## 30. Bidirectional webcam

- Implemented: opt-in; three views; local hiding; withdrawal; session end.
- Verified with two processes on one computer. Two computers pending.

## 31. Webcam transport performance

Two processes, loopback, synthetic frames:
- 8.6 frames per second each way;
- 0.8 ms median frame age;
- encode 0.33 ms, decode 0.22 ms;
- 167 kbit/s; 0.17 % CPU per process;
- sharing off → picture gone in 1.6 ms.

Real pictures are about 0.4–1.4 Mbit/s.

## 32. Shared Feed

- **Blocked.** Retransmitting a Short to another person is not permitted by YouTube's terms.
- The embedded-player route needs checks: the overlay rules, Shorts embedding, app identity, and Qt WebEngine (+~150 MB).
- The fallback is external screen sharing.

## 33. Platform-policy findings

- **Terms of Service:** no "transmit, broadcast" of content; viewing for personal use; embedding "through the embeddable YouTube player" allowed.
- **IFrame API:** play / pause / seek; a minimum 200 × 200 px player.
- **Developer policies** (partly read): do not modify or block player functionality.

## 34. Multiplayer gaze

Lite gaze (guest → host) is preserved and shown in Studio. The symmetric version is not implemented (it depends on the Shared Feed). Experimental.

## 35. Media privacy and permissions

- Off by default; each person their own switch.
- VPN or loopback only; only the approved guest's address.
- A signed, ordered and bounded protocol.
- Never audio, the screen, gaze or the original frames.
- Background removal is never sent without a mask.

## 36. Sliding theme toggle

- One track and one thumb; Black – Gray – White.
- Name and swatches shown; click, drag and keyboard; a 150 ms animation.
- Top bar and Settings.

## 37. Watch Studio and Dual Feed preparation

Queue permissions, the Watch gesture mappings and single-feed targeting as tested functions. Architecture: `WATCH_STUDIO_FUTURE.md`.

## 38. Motion regression

- Gate: no regression in all five configurations; ordinary-activity events 11 → 11.
- Swipe code unchanged. The open-palm tolerance changed.

## 39. Combined performance

Full application, replayed hand recording, 45 s each (PERFORMANCE_012):
- **Recognition latency:** median 10.1–10.5 ms and p99 17.2–20.0 ms in all nine scenarios; 0 frames dropped.
- **Same gestures:** the same 12 gestures were recognized in the same order in every scenario.
- **CPU:**
  - Studio: 2.39 %;
  - plus live preview: 2.90 %;
  - plus gaze: 3.42–3.83 %;
  - Doomscroll Studio with both cameras: 3.25 %;
  - Doomscroll Studio with cameras and gaze: 3.85 %;
  - Broadcast with everything: 4.21 %.
- **UI lateness:** p99 at most 6.3 ms.
- **Studio camera traffic:** 8.2–8.4 frames per second received; encode 0.9 ms, decode 0.14 ms.

## 40. Browser reliability

- **Brief 011:** 18 / 21. **This brief before the fix:** 8 / 10 (one run where YouTube never loaded the video; one page hidden mid-action).
- **Cause:** the off-screen test browser plus Chromium's Windows occlusion tracking. The page's URL was unchanged, so this was not a tab change.
- **After switching that tracking off for the test browser:** 12 / 12, never hidden.
- Not an app defect: a real user's tab is on screen.

## 41. Long-session tests

- Run A is complete (Brief 010).
- B–F are **blocked**: not authorized in this brief.
- Pre-checks done: RAM; C: 21.7 GB free; no Cr24 leftovers; temp folders listed.

## 42. Storage and memory

- **Found:** 219 leftover `is-*` folders (372 MB) from earlier script runs. Not deleted; approval needed.
- **Prevented:** scripts now remove theirs at exit.
- **Other:** the test-browser TEMP fix from Brief 011 holds (0 Cr24 files); the package is built on E:.

## 43. Installer regression

- The 0.12.0b1 package builds, and its self-test passes with an empty data folder.
- The installer scripts are unchanged from Brief 011 (tested then).
- Unsigned; clean machine untested.

## 44. Exact test totals

| Command | Result |
|---|---|
| `ruff format --check`, `ruff check` (src, scripts, tests) | exit 0, exit 0 |
| `pytest` x 3 | 946 passed, 0 failed, 6 skipped each (exit 0); 24 browser fixture tests in each run |
| `pytest tests/hardware --hardware` (real webcam) | 5 passed |
| `pytest tests/live --live-youtube` (real YouTube) | before the occlusion change 8 / 10; after it 12 / 12 |
| Gesture regression gate | no regression in all five configurations |
| Full-application mode benchmark | 9 scenarios, 0 dropped frames, the same 12 gestures in all |
| Two-process media benchmark | 170 / 171 frames each way, 0 rejected |
| Packaged `--self-test` (empty data folder) | PASS (0.12.0b1) |

At the start: 899 passed, 6 skipped. Added 47 tests, removed none. Changed expectations:
- the theme control is now one toggle instead of three buttons;
- Calibration 2.0 uses 13 dots and a sweep group of 13;
- the protocol version is 4;
- the recorder protocol is 2.

## 45. Unexpected failures

- A heatmap paint-time test was slow once (452 ms on its first paint) and passed on rerun.
- The browser fixture test exposed the stale-state race (fixed).
- The first evidence screenshot of the palm was wrong (a scripted swipe), and was replaced by real-extension evidence.
- Live runs: §40.
- Heredoc and apostrophe quoting issues in tooling only.

## 46. Audit 014 findings

`docs/audits/INTEGRATION_AUDIT_014.md`: technical pass; 11 defects fixed; open risks listed.

## 47. Paths

- **Evidence:** `E:\interactive_scrolling\screenshots\brief012\` (01–11 charts; 12 accuracy map; 13–15 gaze; 16 palm; 17–23 Studio; 24–26 toggle; 27 Settings; 28 diagnostics).
- **Data:** `reports\b12\` (`research_final.json`, `studio_media.json`, `modes.json`, `selftest.txt`, `live_*`, `hardware.txt`).
- **Documents:** `docs\benchmarks\GAZE_BENCHMARK_012.md`, `CALIBRATION_BENCHMARK_012.md`, `PERFORMANCE_012.md`.

## 48. Recording and evaluation commands

In BRIEF_012_VALIDATION.md §2:
- `record_gaze.py --note …`;
- `evaluate_gaze_recording.py …`;
- `gaze_research_012.py --dev … --final …`.

## 49. Git and CI

- **Commits:** from `6bdbf9e`, the checkpoint commits listed in PROJECT_STATUS (gaze, playback, toggle, Studio, fixes, scripts, test, docs), under the configured identity, with no trailers.
- **Push:** normal push to `main`, no force.
- **Not committed:** recordings, reports, screenshots and settings.
- **CI:** result in the final delivery message.

## 50. Remaining limitations

- Vertical gaze accuracy.
- Head movement.
- Low light unrecorded.
- Two computers.
- Shared Feed blocked.
- Media not app-encrypted.
- B–F.
- Chrome.
- Unsigned build.
- Independent gesture data.

## 51. Update commands

```powershell
git pull
.venv\Scripts\python.exe -m pip install -e . --no-deps
.venv\Scripts\python.exe -m interactive_scrolling
```

## 52. Extension reload

Required: 0.5.1 → 0.6.0 (protocol 4). At `edge://extensions` press Reload, then reload the Shorts tab.

## 53. Director acceptance checklist

`docs/milestones/BRIEF_012_VALIDATION.md`:
1. Calibration 2.0 and the accuracy map.
2. Protocol-2 recordings.
3. Palm toggle.
4. Studio on two computers.
5. Toggle.
6. Decisions.

## 54. Recommended next phase

1. **A second, short gaze-engine run** on protocol-2 recordings: test the corner-relative iris, lid aperture, look-direction blendshapes and the 1280-pixel input for the vertical axis.
2. **A Shared Feed decision:** the embedded-player prototype after the policy and Shorts checks, or keep screen sharing.
3. **Two-computer Studio validation** over a VPN.

**Not yet:** Dual Feed and communication. They depend on 2 and on media encryption.

## Answers

- **Why was the previous gaze poor?** Vertical gaze had no usable signal (measured against the lids), the first calibration dot was not looked at, and head terms did not generalize.
- **What helped on real observations?** Separate axes with openness and the lid offset vertically, per-eye horizontal offsets, no learned head terms, One Euro filtering, and hiding out-of-range inputs.
- **How much?** Fixation error −19 / −34 / −45 % (untouched: −45 %); vertical −27 to −49 %. The third and ninth targets are not met.
- **Another gaze run?** Yes. The remaining limit is the input; protocol-2 recordings make it measurable.
- **Does the palm toggle reliably?** In automated and real-YouTube tests, yes. On the Director's hand after the tolerance change it is not yet measured.
- **Which Studio parts work?** The workspace, the activity bar, the diagnostics and mutual webcam sharing (one computer, two processes).
- **What is blocked or unverified?** The Shared Feed (blocked); symmetric gaze (depends on it); two-computer media (unverified); plain-LAN media (needs encryption).
- **Ready for Dual Feed and communication?** No. First the Shared Feed decision and media encryption.
