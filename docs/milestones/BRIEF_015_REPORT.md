# Brief 015 report: Product & Design Evolution I (0.15.0b1)

Date: 2026-11-30. Integration Audit 017: `docs/audits/INTEGRATION_AUDIT_017.md`.
Recommendation (Section G): **OPTION B: Brief 015.2.**

Everything below was verified on this one computer, unless a line says otherwise. No
recordings of a person were made. No second computer existed. No purchase, account,
server, router or firewall change was made. "Synthetic" means a generated tone, a drawn
test scene or a generated video, never a person.

---

## Section A: Product development

| Feature | Problem | Solution and architecture | Verification and measured results | Limitations | Human validation |
|---|---|---|---|---|---|
| **Video quality** (M118) | Preview frames were captured at most 1280×720, encoded at JPEG 0.72 and upscaled 1.34× | The capture and JPEG quality follow the painted preview size (`preview.capture_config`, extension 0.6.2+); a setting chooses Automatic / High / Performance, and says it changes only the app's copy | Measured with Edge, the extension and YouTube: 354×630 → **474×842 for a 474×842 painted area** (no upscaling); WebView2 quality is YouTube's adaptive choice (`VIDEO_QUALITY_015.md`) | YouTube's stream quality is not ours to force (no forcing attempted) | whether it looks as sharp as the browser |
| **Application identity** (M119) | YouTube's RMF needs the app identity in the Referer | The player sends `Referer: https://<identity>/` when an identity exists (`product.app_identity`, `player_host`) | Local echo server: the identity arrives with the hook and not without it | **Blocked**: a Windows package identity needs a trusted signing certificate (paid) and the SDK. The Director decides; no identity is invented | the Director's decision |
| **Shared Feed** (M120) | Speed and ownership were not synchronised | The feed carries the Host's **read-back** rate and the owner; the Guest's player sets it through the IFrame API and reports what YouTube applies; old messages default to 1× | `test_coop_feed_rate`, `test_shared_feed`, `test_webview2_player`; impossible rates refused | development feature until the identity exists; the real player's rate following is not measured with real YouTube on two computers | two computers |
| **Voice** (M121) | No voice | WebRTC in its own WebView2 process (`voice/`), signalling inside the encrypted session in signed parts under the 2 KB limit; two explicit switches; an app-controlled permission gate; capture stops on every exit | Synthetic, one computer (`VOICE_ARCHITECTURE_015.md`): DTLS 1.3 / SRTP, Opus 44.8 kbit/s, 0 loss, 30 ms jitter buffer, connect 0.02–0.25 s, silence 0.13 s after mute and 0.36 s after revocation, denied without consent, 0.7 % CPU; end-to-end test of two controllers over a real session | no two-computer test; echo and latency with people unknown; push-to-talk without a control; no ducking | the two-computer protocol |
| **Webcam** (M129) | Unknown real capabilities | `benchmark_camera_015.py`: unique fps, repeats, timing, inference, storage | 30 fps maximum; 60 fps and 1080p requests not honoured (DirectShow claims 60); 253–286 MB/min at research quality | iPhone only as files (no driver installed) | – |
| **Multiplayer security** (M122) | Voice adds a new surface | Voice messages under the session's MAC, sequence and 2 KB rules, after approval, rate-limited; candidates only to the approved friend | `test_coop_voice` (before approval, malformed, flood) and the existing session tests | – | – |
| **Connectivity** (M122) | Friends on different networks | Research: LAN, private VPN (Tailscale, free for personal use), STUN, TURN with prices; real host candidates so VPN paths work | Measured voice cost of a relay: about 50 MB per call-hour, about $0.0025 at $0.05/GB | no TURN (it needs an account and a credential service: an authorisation) | two computers |
| **Previous / next previews** (M123) | – | Not built: the next Short is a personalised recommendation, and extra players are forbidden; a previous-Short thumbnail fits the redesign | – | **Deferred** | – |
| **Playback speed** (M124) | No speed control | `set_playback_rate` with YouTube's own speeds (extension 0.6.3); the rate is read back; re-applied once per new Short | Browser tests; **real YouTube**: 1.5× applied, kept, reported, and the next Short starts at 1× (hence the re-apply) | – | the feel |
| **Auto Scroll / Refresh** (M124) | – | Designs only (`PRODUCT_FEATURES_015.md` §2) | – | **Deferred** (no partial version) | – |
| **Custom effects** (M125) | – | Design only | – | **Deferred** | – |
| **Watch Studio / Dual Feed** (M126, M127) | – | Conditions not met (identity; one autoplaying player per screen) | – | **Not started** | – |
| **Text chat** (M128) | – | Design only | – | **Deferred** (P2) | – |

## Section B: UI/UX evolution

* **Design system.** Tokens for three themes, with measured WCAG contrast: every text
  token at or above 4.5:1. The components are documented (`UI_DESIGN_SYSTEM_015.md`).
* **Main interface.** Unchanged layout. Brief 015 added the speed control under the Short,
  the voice controls in the Together panel and the research REC sign. The redesign is
  **not done**.
* **Settings consolidation.** Not done: still eleven pages. A six-category proposal is in
  the design document.
* **Settings search.** Done. Every result opens, scrolls to, focuses and outlines a visible
  control, and a test checks every result.
* **Diagnostics consolidation.** Done: Tracking / Performance / System & Logs, with no
  configuration controls (tested).
* **Accessibility.** Every control is named and focusable (two fixed); Reduced Motion
  follows Windows; status is shown in text, not colour alone. No Narrator session was run.
* **Theme consistency.** All new widgets use the tokens. The research REC sign is
  deliberately red in every theme.
* **Visual review.** Three themes at 100 / 125 / 150 % and at 1920×1050
  (`screenshots/brief015/review/`, 24 images).
* **Defects found and fixed:**
  * the Diagnostics strip clipped its text at every scale;
  * the extension setup steps appeared twice;
  * two controls had no accessible name.
* **Performance impact.**
  * Theme switch 183 ms (the slowest UI action).
  * Diagnostics opens in 16 ms.
  * No UI stalls.
  * Gesture latency is unchanged in every combined scenario.
* **Screenshots.** `screenshots/brief015/`:
  * `settings_search_*`, `diagnostics_*`;
  * `voice_panel_connected`;
  * `research_*`, `annotator_synthetic`;
  * `review/*`.

**Is the UI a stable foundation for Briefs 016–017?** It is stable (all tests pass; no
regressions), and its Diagnostics › Tracking tab is the right home for the CV work. But it
is **not** the modernised UI 2.0 the brief requires. Building Brief 016's new feedback onto
the current layout and redesigning afterwards would mean doing that work twice. Hence
Option B.

## Section C: Computer Vision research readiness

**Frozen.** The gesture, motion, gaze and vision code is unchanged since Brief 014. The
historical gate passes all five configurations, **five runs, byte-identical**. H013-01 is
untouched, and the tools refuse it.

**Infrastructure** (`CV_RESEARCH_LAB_015.md`):

* **Camera support and benchmark.** Discovery and measured modes; the laptop webcam gives
  30 fps at most. Virtual cameras are measurable (repeated-frame detection), but none was
  installed.
* **Offline import.** HEVC `.mov` with variable frame rate; the timestamps match ffprobe
  within 2 ms.
* **Raw recording.** MJPG segments plus a per-frame sidecar on one `perf_counter_ns`
  clock. Drops are recorded; integrity is verified by checksum.
* **Hand observations.** 21 landmarks, world landmarks, handedness and score per frame.
* **Gaze observations.** Raw face video, gaze-target events, a sync flash and the
  calibration copy. There is **no offline gaze replay yet**.
* **Engine logging.** Pose, phase, candidates, rejection (code, measured, required) and
  events per frame, plus actions and modes in live sessions.
* **Annotation.** A window with in/out points, a label taxonomy including circles and
  double fists, confidence classes, and prompts as drafts only.
* **Dataset separation.** Session groups never span roles. Holdouts open once for one
  frozen candidate and are refused otherwise.
* **Replay.** Through the frozen engine, as a dry run, with lower-fps and frame-loss
  simulation.
* **Failure analysis.** Six suspicion kinds. On S13 it finds the known phase lock; its
  precision is unmeasured until labels exist.
* **Storage.** 0.3 GB/min, with a preflight 5 GB margin.
* **Privacy.** Consent for each recording; nothing uploaded or committed; no biometric
  identification.

**The ten questions:**

1. **Same video, several future tracking algorithms?** **Yes.** Raw frames are kept, and
   `replay` / `research_analyze_015 --replay` run any tracker factory on them. The video is
   MJPG at quality 95, so it is not lossless; the effect of that on tracking has not been
   measured (a Brief 016 first check).
2. **Tracking failure versus recognition failure?** **Yes, in principle.** The sidecar
   separates tracking output (hands present, landmarks) from engine decisions (candidate,
   rejection code). Annotation adds what really happened. The analysis already flags
   "tracking lost right after fast motion" separately from rejections.
3. **A missed upward gesture and its return?** **Yes.** The `missed_then_opposite`
   detector, the clip windows and the annotation window (frame by frame, with the rejection
   reason) were shown on S13 (`b13_rhythm_up_x6`).
4. **Intentional motion separately from reset motion?** **Yes.** `intended_*`,
   `natural_return` and `deliberate_reverse` are separate labels, and the score counts
   commands during labelled returns.
5. **Tracking performance independently of recognition?** **Partly.** Replay can compare
   trackers on the same frames (detection rate, dropouts, jitter). There is no ground truth
   for landmark accuracy (no hand keypoints are labelled), so it is a relative comparison.
6. **30 and 60 fps correctly?** **Yes, for files.** Real timestamps are kept (variable
   frame rate) and `thin(fps=…)` simulates lower rates on real time. The webcam cannot
   deliver 60 fps; 60 fps data must come from the iPhone (route A) or another camera.
7. **Gaze from higher-quality eye-region observations?** **Partly.** Full frames with the
   face, target events and the calibration are recorded. But the webcam is 720p (eye
   regions are small), and **an offline gaze-replay tool is not built**. iPhone 1080p
   imports would help.
8. **Data for lightweight temporal ML?** **Yes.** Aligned landmark sequences, interval
   labels with classes, protected splits and label-correct augmentation. No model is
   trained (not authorised).
9. **Evaluate without contaminating independent data?** **Yes.** Holdout roles are tied to
   session groups, refused by the tools, opened once with a frozen commit and
   configuration hash, and spent afterwards (tested).
10. **Genuinely ready for Brief 016?** **Yes for hand motion; partly for gaze.** Data can
    be collected, verified, annotated, replayed and evaluated without contamination. Before
    or early in Brief 016, two things remain:
    * measure MJPG and recorded-frame effects on tracking (a first check in the guide's
      Session 0);
    * build offline gaze replay from recorded frames.

## Section D: Director Data Collection Guide

`docs/research/DIRECTOR_DATA_COLLECTION_GUIDE_016.md` is generated from the protocol code by
`scripts/research_guide_016/make_guide.py`. It covers:

* exact camera setup;
* preflight commands (free space, camera discovery, the benchmark, a test recording and a
  look at it);
* **28 recordings, each with all 25 fields the brief lists**;
* the recording order with breaks, over three days.

| Session | Recordings | Recording time | Storage |
|---|---|---|---|
| 0, preflight | D016-00 | 23 s | 0.1 GB |
| A, development (L1 room light) | D016-01 to D016-06 (P01–P06), D016-N1 (10 min activity), D016-G1/G2 (gaze), D016-S1 (natural 10 min, Live, in the app) | 35 min | 10.4 GB |
| B, validation (daylight; gaze under a lamp) | V016-01 to V016-03, V016-N1 (5 min), V016-G1 | 13 min | 3.8 GB |
| C, independent (never inspected) | H016-01 to H016-04, H016-N1 and H016-N2 (2 × 10 min activity, hands in and out of view), H016-G1/G2 (after a fresh calibration), H016-S1 (natural, holdout) | 41 min | 12.2 GB |
| optional iPhone | I016-01 to I016-03 (1080p60, filmed alongside the laptop, aligned by a clap or the sync flash, imported) | 6 min | about 9.3 GB |

**Total: about 88 minutes of recording, 27 GB (laptop only)**, plus about 3.5 h with setup
and breaks.

**Coverage.**

* Motion: upward, downward and horizontal strokes, flicks and slow strokes, rhythmic
  series, natural returns, deliberate reversal, missed-stroke recovery, entering, leaving
  and occlusion, whole hand, distance, amplitude, relaxed strokes.
* Static gestures: open palm, half-heart.
* Brief 016 candidates: circles both ways, finger and whole hand; double fists, each hand.
* Look-alikes: casual opening and closing, arbitration conflicts.
* Ordinary activity.
* Gaze: nine targets, head motion, distance, head rotation, eyes closed, off-video,
  look-away.

**Labels.** Labels come from the Director; prompts are only drafts.

**Integrity.** `research_dataset_015.py verify`.

**Fallbacks.** A laptop-only route is complete without the iPhone; a USB-webcam fallback
is described.

**Tested commands.** Every command form was run in PowerShell. Recordings of a person were
replaced by `--synthetic`, which is stated in the guide.

The amounts are justified, and their limits stated, in `DATASET_PROTOCOL_016.md`:

* one prompted take separates a ≥ 90 % engine from a ≤ 75 % one;
* 20 minutes of independent activity bounds false recognitions at about 9 per hour, which
  is not product level (that would need about 3 hours).

## Section E: Quality and delivery

| Item | Status |
|---|---|
| Final version | **0.15.0b1** (beta, not released, no tag); browser extension **0.6.3** |
| Local HEAD and push | see "Delivery state" at the end of this report |
| Commit history | 40 commits since Brief 014's `dc184b6`; `git log --oneline dc184b6..HEAD` |
| CI | **unverified**: no authenticated CI access was used |
| Tests, final code | full suite (all but hardware) three runs: 1043 passed / **1 failed** / 1 skipped, then 1044 passed / 0 failed / 1 skipped twice |
| Skipped | 1: the opt-in real-YouTube test, run separately with `--live-youtube` (passed, including playback speed) |
| Deselected | 5 hardware tests, run separately with `--hardware`: 5/5 passed (real webcam) |
| Intermittent | the browser tests `test_the_page_reports_where_the_short_is_on_the_screen` and `test_tab_navigation_leaves_and_returns_to_shorts` (shared browser window state). **Pre-existing**: 2 of 4 runs failed on the commit before Brief 015's browser changes. Not fixed; Brief 015.2 should isolate them as was done for the new speed test |
| Regression gate | no regression in all five configurations, five runs, byte-identical |
| Lint, formatting | clean (ruff) |
| Integration audit | `docs/audits/INTEGRATION_AUDIT_017.md` (15 defects found and fixed in this run, 8 open risks) |
| Package | `dist\InteractiveScrolling-0.15.0b1-windows-x64.zip`: 164.7 MB, 383 MB unpacked; self-test PASS with an empty data folder; the frozen build starts its voice process |
| Installer | per-user installer included (`Install.cmd`); **unsigned**; not published; no certificate bought |
| Security limitations | the session assumes a private network (no internet path by design); voice candidates expose the private IP to the approved friend only; the Shared Feed has no app identity; the installer is unsigned |
| Two-computer validation | **not performed** (one computer); protocol in `MULTIPLAYER_CONNECTIVITY_015.md` §5 |
| Clean-machine validation | **not performed** |
| Update commands | `git pull`, then `.venv\Scripts\python.exe -m pip install -e .` (no new dependencies in this brief), then start `.venv\Scripts\python.exe -m interactive_scrolling` |
| Extension | **reload required** (edge://extensions › Interactive Scrolling › Reload): 0.6.3 adds playback speed. An older extension answers speed requests with "invalid command"; everything else keeps working |
| Director checklist | `docs/milestones/BRIEF_015_VALIDATION.md` |
| Remaining blockers | application identity (certificate and SDK, the Director's decision); a second computer for voice and the Shared Feed; the Director's data collection for Brief 016 (after Brief 015.2) |

Evidence (40 items; `reports/` and `screenshots/` are local and never committed):

1. `reports/b15/gate_run1.txt` … `gate_run5.txt`: gate ×5
2. `reports/b15/final_suite1.txt` … `final_suite3.txt`: final full suites
3. `reports/b15/suite_run1.txt` … `suite_run3.txt`: earlier full suites
4. `reports/b15/hardware.txt`: real webcam 5/5
5. `reports/b15/browser_fixed*.txt`: browser directory runs
6. `reports/b15/build.log`: build
7. `reports/b15/selftest.txt`: packaged self-test
8. `reports/b15/modes.json`: combined workloads
9. `reports/b15/modes_with_voice.json`: workload with a voice call
10. `reports/b15/modes_research.json`: workload with research recording
11. `reports/b15/voice_probe.json`: voice measurements
12. `reports/b15/voice_probe_concurrent.json`: voice during the benchmark
13. `reports/b15/ui_performance.json`: UI timings
14. `reports/b15/camera_devices.json`: camera discovery
15. `reports/b15/camera_benchmark_msmf.json`: webcam modes (Media Foundation)
16. `reports/b15/camera_benchmark_dshow.json`: webcam modes (DirectShow)
17. `reports/b15/camera_storage_msmf.json`: research storage need
18. `reports/b15/analysis_s13_right.json`: failure analysis on S13
19. `tests/live` run output (playback speed on real YouTube; console)
20. `reports/b15/identity_mechanism.json`: the Referer mechanism (`verify_player_identity_015.py`)
21. `docs/benchmarks/VIDEO_QUALITY_015.md`: preview measurements
22. `screenshots/brief015/annotator_synthetic.png`
23. `screenshots/brief015/research_privacy_consent.png`
24. `screenshots/brief015/research_privacy_recording.png`
25. `screenshots/brief015/research_privacy_saved.png`
26. `screenshots/brief015/research_rec_sign.png`
27. `screenshots/brief015/voice_panel_connected.png`
28. `screenshots/brief015/settings_search_results.png`
29. `screenshots/brief015/settings_search_opened.png`
30. `screenshots/brief015/diagnostics_tracking.png`
31. `screenshots/brief015/diagnostics_performance.png`
32. `screenshots/brief015/diagnostics_system.png`
33. `screenshots/brief015/review/` (24 images: themes × scales)
34. PowerShell runs of every guide command form (synthetic substitution), recorded in this run
35. Synthetic protocol recordings P00, G02 and P01 verified (`research_dataset_015 verify`: ok)
36. The HEVC import against ffprobe (`test_research_video_import.py`)
37. The voice end-to-end test over a real session (`test_voice_e2e.py`)
38. The frozen build's voice process start (2.1 s, clean exit)
39. The accessibility audit output (every control named; recorded in UI_DESIGN_SYSTEM_015 §4)
40. The bisection of the browser intermittency (pre-existing on the earlier commit: 2 of 4 runs)

## Section F: Completion decision

| Milestone | Classification |
|---|---|
| M117 Baseline and execution | Implemented and verified |
| M118 Video quality | Implemented and verified (measured); human validation pending (perceived sharpness) |
| M119 Application identity | Partially implemented: mechanism verified; **blocked** (certificate / SDK, the Director's decision) |
| M120 Shared Feed completion | Partially implemented: speed and ownership added; identity blocked; two-computer validation pending |
| M121 Native voice | Implemented, human validation pending (one computer, synthetic audio; push-to-talk control and ducking not done) |
| M122 Multiplayer security and connectivity | Implemented and verified as far as one computer allows (security tests, research, protocol); two-computer validation pending |
| M123 Previews | Deferred (platform rules) |
| M124 Speed / Auto Scroll / Refresh / registry / arbitration | Partially implemented: speed implemented and verified on real YouTube; Auto Scroll, Refresh and registry deferred; arbitration documented |
| M125 Custom effects | Deferred |
| M126 Watch Studio | Not started (conditions not met) |
| M127 Dual Feed | Not started (conditions not met) |
| M128 Room text chat | Deferred |
| M129 Camera and iPhone compatibility | Implemented and verified (webcam measured; iPhone file import verified with a generated clip); real iPhone pending (by the brief) |
| M130 CV research lab | Implemented and verified (synthetic and historical data) |
| M131 Annotation and dataset | Implemented and verified |
| M132 Offline replay and failure analysis | Implemented and verified (precision of the suspicion detectors unmeasured until labels exist) |
| M133 Director Data Collection Guide | Implemented and verified (commands run) |
| M134 UI/UX 2.0 | **Partially implemented**: search, Diagnostics, Reduced Motion, audit and review done; redesign and consolidation not done |
| M135 Architecture, regression, performance, packaging | Implemented and verified: gate ×5, suites, combined benchmarks, build and self-test |

**Product readiness: further product development required.** Voice, speed and the research
features exist; the Shared Feed is blocked by the identity; Auto Scroll, Refresh and the
redesign are missing.

**UI readiness: further UI consolidation required.**

**Computer vision research readiness: ready for Director data collection and Brief 016**,
with two early items in Brief 016: the recorded-frame tracking check and offline gaze replay.

**Public release readiness: not ready.**

* Motion targets not met.
* No application identity.
* No two-computer validation.
* Unsigned installer.
* No clean-machine test.

Public release remains unauthorised.

## Section G: Next run recommendation

**OPTION B: Brief 015.2, Product & Design Evolution II.**

Why: two of the brief's own conditions for Option B hold.

* **UI consolidation is unfinished.** The brief requires UI 2.0 in Brief 015, and Briefs
  016 and 017 will build on it. The redesign of the main layout, the compact controls and
  the Settings consolidation did not happen.
* **Authorised product functionality remains incomplete.** Auto Scroll and Refresh
  (M124), custom effects (M125) and the previous-Short preview (M123) are authorised and
  designed but not built.

Brief 016's targets do not wait on these, but its new feedback (circular progress, motion
confidence, lifecycle) needs the final layout to land in.

**Exact remaining scope for Brief 015.2:**

1. **UI 2.0.**
   * the main layout (content-first, collapsible participant panels, remote camera right,
     previous-Short thumbnail);
   * a compact control strip with progressive disclosure (microphone, speaker, speed,
     Auto Scroll, refresh, effects);
   * Settings consolidated into about six categories;
   * an icon set;
   * a Narrator pass;
   * a 175 / 200 % review.
2. **Auto Scroll and Refresh**, with live-site verification (designs in
   `PRODUCT_FEATURES_015.md`).
3. **The gesture-action registry** (no new recognition).
4. **Custom effects** (local, validated files).
5. **Voice:** a push-to-talk control, and ducking if listening tests support it.
6. **Offline gaze replay** from research recordings, and the recorded-frame tracking check
   (these could also open Brief 016).

**Not in Brief 015.2:**

* the application identity (waits for the Director's certificate decision);
* the two-computer validation (waits for a second computer);
* any recognition change (Brief 016).

The data collection should take place between Brief 015.2 and Brief 016, as the roadmap
orders it.

---

## Delivery state

* All Brief 015 work is committed locally on `main`.
* **The push was not performed.** `git push origin main` was refused by the permission
  system in this environment. It was not retried or worked around.
* The remote `origin/main` is still at `dc184b6` (Brief 014).
* Local `main` is **33 commits ahead**: 32 commits up to `85af751`, plus the commit that
  adds this section. The exact HEAD is the commit that adds this section:
  `git log -1 --oneline`.
* To publish to the private repository, the Director runs `git push origin main` in
  `E:\interactive_scrolling`.
* Nothing was tagged or released, and the repository's visibility was not changed.
