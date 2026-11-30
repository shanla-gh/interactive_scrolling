# Engineering Brief 014: report

Motion Engine 4.0 investigation, real-world intelligence and independent multiplayer.
Version 0.14.0b1 (beta, not released). Start: `0432fd0` (0.13.0b1), which was already on
`origin/main` (0 unpushed commits at the start).

> **Motion Engine conclusion: MOTION ENGINE TARGETS NOT MET — FURTHER OPTIMIZATION REQUIRED**
>
> **Overall product readiness: NOT READY FOR PUBLIC RELEASE.** Blockers:
> - the motion engine (independent: 64 % of prompted gestures, 6 wrong-direction commands);
> - a YouTube application identity for the Shared Feed player;
> - no two-computer verification.

## A. Motion Engine

1. **Starting state.**
   - Branch `main` at `0432fd0`, clean tree, identical to `origin/main`.
   - The 0.13 engine.
2. **New recordings.**
   - Two development sessions: right hand and left hand, 274 s each at 30.0 fps, 1280 × 720,
     landmarks only (no images).
   - One independent session, H013-01 (right hand).
   - No new gaze recording.
   - 18 labelled segments per session, including fast flicks, natural returns, whole-hand
     swipes, small ups that must not count, a deliberate reversal, rhythmic series, stop,
     half-heart and 45 s of ordinary activity.
   - Frame delivery is irregular: 5 % of intervals exceed 50 ms (max 86 ms).
3. **Dataset separation.**
   - Development: the two sessions.
   - Independent: H013-01, read as a manifest only until a frozen commit, then evaluated once
     by a guarded mode.
   - Regression: the four historical recordings. The gate is now pinned to them.
4. **New-data baseline (0.13 engine)** (`MOTION_BENCHMARK_014.md`):
   - default: 71/106 (67 %), wrong 22, true duplicates 0, 8 recognitions in 150 s of
     negatives, decision p95 0.528 s;
   - personal: 71/106, wrong 23;
   - finger only: 67/106, wrong 22, 3 negatives;
   - hybrid: 73/106, wrong 22, 3 negatives.
   - The Brief 013 "11 accidental events" were engine recognitions in negative segments (what
     Live mode would dispatch), not executed browser actions.
5. **Missed fast flicks and first strokes.** Rejection reasons:
   - pose lost during fast motion: 41 (about half of real strokes show the pointing pose in
     under 50 % of their frames);
   - too short: 94;
   - strokes suppressed in a locked phase: 28;
   - vertical strokes committed to a horizontal direction at onset: about 40;
   - not armed (hand re-detected while moving): 5;
   - tracking loss: the hand is present in only 55–100 % of the frames of failing segments.
   - These are recognition failures, except for the tracking gaps, which no recognizer can
     recover.
6. **Duplicates.** Time-aligned scoring found **0 true duplicates** (no stroke produced two
   events) on development and independent data. The prompt-based "duplicates" are extra
   repetitions the Director made beyond the prompt.
7. **Remaining wrong-direction actions.** A **phase lock**:
   1. a missed first stroke;
   2. its natural return fires as the opposite command;
   3. every later real stroke is suppressed as that false command's "return".
   - Rhythmic up: 0 Up, 5 Down (development). Left-hand Left: 0 Left, 5 Right.
   - Brief 013's partial memory does not cover it, because it requires the pointing pose held.
8. **Latency decomposition** (`MOTION_FAILURE_ANALYSIS_014.md` §6):

   | Component | Measured |
   |---|---|
   | Camera interval | 32 ms median |
   | Processing | 10 ms |
   | Stroke start → qualified | 0.175 s median, 0.369 s p95 |
   | **Qualified → confirmed** | 0 s median, **0.528 s p95**: Up never waits; Down waits in 43 of 46 (flick recovery: the finger reads curled at the bottom, so the Down is decided when the return begins) |
   | Dispatch → verified | 150 ms (scripted browser) |

   The Brief 013 "607 ms" uses the same definition (qualified → confirmed) on a different
   recording.
9. **Alternative tracking.**
   - Camera limited to about 30 fps.
   - No image data, so no optical flow or image-based checks.
   - Heavier hand models were not evaluated (minimum hardware; tracking is not the dominant
     limit).
10. **Alternative recognition architectures** (`MOTION_EXPERIMENTS_014.md`):
    - movement-history speed arbiter, three versions;
    - pose relaxation, two versions;
    - open-palm whole-hand swipes;
    - direction re-commitment;
    - whole-hand detector with a pointing onset;
    - lower distance;
    - a pose-free movement-segmentation recognizer (Z);
    - a session-separated logistic model (F);
    - downward-wait changes;
    - flick-recovery change.
11. **Finger-specialized results.** The finger-only style is no better: recall 67 vs 71.
    It does reduce negative-activity recognitions (3 vs 8 in 150 s).
12. **Whole-hand results.**
    - 3–4 of 8 on development data, **0 of 8 independent**.
    - The Director's whole-hand swipes use an open palm, which the stop-pose rule excludes.
    - Allowing it (with a stop-release guard) gains only one stroke.
13. **Hybrid.** 73/106 (best correct count) with 3 negatives, same wrong count.
14. **Machine learning.**
    - Logistic regression with causal features, trained on one session and tested on the
      other: 75 % stroke / return accuracy, **below** the plain speed rule (77–80 %).
    - The data does not support a learned classifier.
15. **Selected implementation.** **Unchanged 0.13 recognition.** Every experiment is kept as
    an option (off).
16. **Rejected approaches.** All in item 10 (numbers in the ledger). The pose-free recognizer
    produced 44–54 false events in 150 s. The arbiter held back 8 real strokes for every 5
    returns.
17. **Return suppression.** It works after a recognized stroke (finger up with return 10/10
    development, 5/5 independent). It fails after a missed stroke (the phase lock).
18. **Tracking dropout.** A gap cancels the candidate; it does not create an opposite action
    by itself. The phase lock arises from the *missed* stroke, not from the gap.
19. **Repeated gestures.**
    - Rhythmic down 7/8 development and 4/4 independent.
    - **Rhythmic up 4/12 and 1/6** (phase lock).
    - Throughput is not limited by cooldown: events about 1.1 s apart were recognized in
      series.
20. **Deliberate reversals.** Up-then-down 4/8 development, 3/4 independent.
21. **Per-direction recall (independent, default).**
    - Up 14/25 (CI 37–73 %);
    - down 14/20 (48–86 %);
    - left 2/4;
    - right 4/4 (51–100 %).
22. **Per-direction precision (independent).** 0.88 / 0.82 / 1.0 / 0.57.
23. **Wrong direction.** 22 development, **6 independent**.
24. **Duplicates.** 0 true (both datasets).
25. **Negative activity.** 3.2 recognitions per minute development (150 s); 0 in 75 s
    independent. No 30-minute recording exists.
26. **Recognition and external-action latency.**
    - Decision p95: 0.528 s development, 0.59 s independent.
    - Confirm (stroke + decision) p95: 0.68–0.69 s.
    - Plus about 150 ms for the browser action.
27. **Resources.** See `PERFORMANCE_014.md`.
28. **Independent H013-01.** 34/53, 6 wrong, 0 true duplicates, 0 negatives in 75 s, decision
    p95 0.59 s, whole-hand 0/8, rhythmic up 1/6 (`MOTION_INDEPENDENT_EVALUATION_014.md`).
    Now spent.
29. **Remaining limitations.**
    - the phase lock;
    - pose robustness in fast motion;
    - open-palm whole-hand swipes;
    - the Down decision wait;
    - tracking gaps in some segments;
    - small negative and independent datasets.
30. **Recommended next motion work.**
    1. A Director decision on an intent cue for scrolling series. Motion alone is ambiguous,
       so options include a held pointing pose before the first stroke, or open-palm swipes
       with a Play/Pause redesign.
    2. A pose classifier robust to motion blur, measured on these sessions.
    3. A fresh independent recording (H014-01) and 10 minutes of ordinary activity.

**Answers.**
- *Does prioritizing the index finger improve performance?* **No.** Finger-only is 67 vs 71
  correct; it only reduces false recognitions (3 vs 8 per 150 s).
- *Which architecture works best on real recordings?* The existing multi-detector engine.
  Hybrid style is marginally best (73).
- *Are rapid flicks recognized more reliably?* **No change.** Independent: flick down 5/5,
  flick up 3/5 with 1 wrong.
- *Are wrong return-motion commands prevented?* After recognized strokes, yes. After missed
  strokes, **no** (the phase lock).
- *Are repeated gestures responsive?* Downward series yes. **Upward series no** (rhythmic up
  1/6 independent).
- *Has the 607 ms p95 decision delay improved?* No change in recognition. On the new data the
  same component is 0.528 s (development) and 0.59 s (independent); the source is now
  identified.
- *Are duplicate gestures eliminated?* No true duplicates were observed (time-aligned) in
  either dataset. The earlier counts were extra repetitions.
- *Does the engine meet the acceptance targets?* **No.**
- *What remains unresolved?* Items 29.
- *Is another dedicated Motion Engine run necessary?* **Yes**, after the Director's decision on
  an intent cue (item 30).

## B. Gaze

- **Data:** no new gaze recording.
- **Estimator:** Engine 2.0. The Brief 013 result is reproduced: 426 → 112 px; vertical
  thirds 7/8; the method gives the gain, the gate threshold none.
- **Accuracy:** horizontal 73 px and vertical 57 px median absolute error (development).
- **Coverage:** 1.0 on the evaluation dots.
- **Look-away:** shown during 26 % of look-away time. A range margin of 0.25 gives 16 % at
  unchanged coverage, but it is not adopted without held-out data.
- **Jitter and transition latency:** unchanged from Brief 013 (no new data).
- **Independent evaluation:** none.
- **Normal Mode:** tests pass; physical check pending.
- **Recommendation:** keep gaze hidden in public builds.

## C. Multiplayer and media

- **Policy review (2026-11-30):**
  - RMF and the API Services Terms of Service were read in full.
  - Developer Policies III.E, III.G and III.I were read **only as a summary**, so the review
    is still not complete.
  - New constraints:
    - the desktop Referer must carry a registered application identity;
    - only one auto-playing player per screen (this conflicts with Dual Feed);
    - no background playback;
    - "use one of the OS-provided WebView types when available".
- **Shared Feed architecture:**
  - unchanged model: the Host is authoritative for video id, play/pause, position and
    revision;
  - nothing is retransmitted;
  - the player is now Microsoft Edge WebView2 in its own process.
- **WebView2 vs WebEngine:** equal playback (5/5; pause 0.022 s; resume 0.27–0.30 s) at +4 MB
  instead of +300 MB; the frozen build plays. Decision: WebView2.
- **Synchronization** (real Guest player, simulated Host timeline, one computer):

  | Measure | Result |
  |---|---|
  | Position error, median | 0.11–0.17 s |
  | Pause / resume propagation | 0.73–0.99 s |
  | Video change → playing | 0.50–0.53 s |
  | Traffic | about 130 B/s |

- **Packaging:** WebView2 is in the package. The Shared Feed is still a **development feature**
  until the application identity is decided.
- **Session encryption and peer authentication:**
  - all session channels run over TLS 1.3, with the certificate fingerprint bound into both
    authentication MACs;
  - downgrade is refused;
  - automated tests only, no external audit.
- **Webcam:** unchanged (24 fps loopback, TLS 1.3).
- **Voice:** deferred (architecture document).
- **Dual Feed:** deferred (prerequisites and the one-autoplay rule).
- **Two-computer validation:** **not done** (not authorized or available).
- **Discord:** still needed for voice only (with a working Shared Feed).
- **Tailscale:** no longer needed for gaze or webcam on a private network. Internet sessions
  still need a VPN.

## D. Product and delivery

- **Custom effects:** deferred (P0 unresolved). Architecture in
  `docs/architecture/CUSTOM_EFFECTS.md`.
- **Milestone tracker:**

  | Milestone | Status |
  |---|---|
  | M104 Data inventory | done |
  | M105 Root causes | done |
  | M106 Alternative architectures | evaluated; none adopted |
  | M107 Lifecycle improvements | evaluated; none adopted |
  | M108 Lab and independent evaluation | done; **targets not met** |
  | M109 Gaze | reproduced; look-away candidate; no new data |
  | M110 Shared Feed | WebView2 player + sync; identity blocker |
  | M111 Session security | done (automated checks) |
  | M112 Webcam | preserved, measured |
  | M113 Voice | deferred |
  | M114 Dual Feed | deferred |
  | M115 Effects | deferred |
  | M116 Product | done |

- **Unresolved blockers:**
  - motion targets;
  - YouTube application identity;
  - Developer Policies III.E/G/I read only as a summary;
  - two-computer verification;
  - 30-minute negative data;
  - a fresh independent motion recording.
- **Unexpected failures:**
  - TLS ticket stalls (3 of 40 connects; fixed);
  - the refusal race (1 of 3 suite runs; fixed);
  - a gate false regression (glob; fixed);
  - the aligned-scoring matching bugs (fixed before any comparison);
  - the Brief 013 507 ms stall: not reproduced, not attributed.
- **Test totals:**
  - final code, three runs: **991 passed, 6 skipped, 0 failed** (exit 0 each);
  - real webcam 5/5;
  - real YouTube 10/10;
  - gate clean ×5;
  - packaged self-test PASS.
- **Audit:** `docs/audits/INTEGRATION_AUDIT_016.md`.
- **Evidence:**
  - `screenshots\brief014\` (17 files, `INDEX.md` maps the 32 items);
  - `reports\b14\` (inventory, baselines, experiments, holdout result, sync runs, look-away
    sweep, suite logs, hardware, live, modes, build, self-test).
  - Neither folder is committed.
- **Commits:** on `0432fd0` (see the delivery summary). Owner's identity, no assistant
  attribution, no force-push.
- **Push / CI:** see the delivery summary.
- **Installer:** 164.6 MB zip, self-test PASS, unsigned, no clean-machine test.
- **Update commands, extension (unchanged 0.6.1, no reload), checklist and recording
  requests:** `BRIEF_014_VALIDATION.md`.
- **Recommended Brief 015:**
  1. A Director decision on the scrolling-series intent cue, then motion work on pose
     robustness under motion, evaluated on a fresh H014-01.
  2. Application identity (MSIX) and the full policy reading, before the Shared Feed leaves
     development.
  3. A two-computer session test (encryption, webcam, Shared Feed).
  4. Voice in the WebView2 process.
