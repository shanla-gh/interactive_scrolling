# Brief 015.2 report: Product & Design Evolution II (0.15.2b1)

Date: 2026-12-01. Integration Audit 018: `docs/audits/INTEGRATION_AUDIT_018.md`.
Director checklist: `docs/milestones/BRIEF_015_2_VALIDATION.md`.

**Recommendation (Section G): no further product run first.** The Director collects the
*Essential* recordings, then Brief 016 (Computer Vision Evolution) starts on that data.

Ground rules for everything below:

* Everything was verified on this one computer unless a line says otherwise.
* **No recording of a person was made or kept.** The camera measurements counted unique
  frames in memory only.
* There was no second computer. No purchase, account, certificate, server, router or
  firewall change was made.
* "Synthetic" means a generated tone, a drawn scene or a generated video, never a person.
* Recognition is **unchanged**: no file under `gestures/`, `motion/`, `gaze/`, `vision/`,
  `core/` or `config/` changed. The regression gate shows no regression in its five
  configurations.

---

## Section A: Product features

Status classes:

* **Complete**: implemented and verified automatically, including on real YouTube where it
  applies.
* **Complete, needs a person**: implemented and verified automatically; quality or feel needs
  a human.
* **Development feature**: works, but is gated by the missing YouTube application identity.
* **Redesigned, not built**: the evidence says not yet.
* **Not done**.

| Milestone | Feature | Status | What was done and measured | Limits |
|---|---|---|---|---|
| M137 | Intermittent browser failures (P0) | **Complete** | Root cause found: Edge's implicit sign-in and sync installed an extension, whose welcome tab and sync dialog took focus from the test's Shorts tab. Test browsers now run with sync off and only the project's extension, and a teardown guard fails any test whose browser opened pages by itself. Before: 6 of 16 runs failed. After: 10 of 10 passed, and the final browser-directory runs are in Section E. | – |
| M138 | YouTube video quality (P0) | **Complete, needs a person** | Paused same-frame comparison of the app's preview against the browser's own pixels (SSIM / PSNR). Automatic: median SSIM 0.972 (0.957–0.980, 11 runs). High: 0.977–0.982. Performance: 0.90–0.94. Four of 21 first-run "failures" were a measurement artefact (the screenshot re-rendered at scale); fixed, after which 11/11 matched. No "Balanced" profile is needed. | YouTube's stream resolution cannot be forced (not attempted) |
| M139 | Application identity and the Shared Feed (P0) | **Development feature** (identity blocked) | Identity lifecycle, development and production routes, and a policy review in `PLAYER_IDENTITY_015.md`. The Referer mechanism is verified locally. The Shared Feed follows speed with the real WebView2 player: median 170 ms at 1× and 380 ms at 1.5× (loopback). | Needs a trusted signing certificate, or the Director's authorization for a self-signed trust install. No certificate was bought and nothing was installed. |
| M140 | Voice evolution (P0) | **Complete, needs a person** | Input meter, push-to-talk (Hold to talk), immediate stop when the microphone disappears, Reconnect, and Mute in the strip. Tested between two controllers over a real session with generated audio. | Echo cancellation is the browser's own processing (requested and applied). Its effect, latency with people and real rooms need two computers. |
| M141 | Action registry, speed, Auto Scroll, Refresh (P0) | **Complete** | One registry for target, mapping, sharing and effect trigger; a router; an outcome bus. Auto Scroll relies on YouTube's measured looping: Shorts set `loop`, so there is no `ended` event and the wrap is detected at the end. It never acts during an advertisement, switches itself off after two failures or on emergency stop, and is never automatic. Refresh is your own browser only. Real YouTube (live test): a 28.7 s Short counted as played through and Auto Scroll moved on; Refresh succeeded; 1.5× was kept. | Future gesture actions are prepared in the registry, but no new recognizer exists (Brief 016). |
| M142 | Previous / next previews (P1) | **Complete** | Last-seen frames of the neighbouring Shorts, remembered only after two consecutive sightings, drawn as strips at 0.55 opacity. An unknown neighbour shows nothing. Nothing is predicted or recommended. | Only Shorts you have already seen can appear. |
| M143 | Custom effects (P1) | **Complete** | Image, GIF or WAV, validated by content and size. Effects play only on confirmed results, once per result, with a cooldown. The layer is transparent to the mouse, sits over the app's own preview only, and keeps effects local. The first sound froze the UI for about 1 s; it is now played off the UI thread (Section E). | – |
| M144 | Watch Studio (P1, conditional) | **Development feature** | Doomscroll / Watch tabs; a shared queue (25 entries, inside the 2 KB message limit); Host-authoritative playback; Brief 012 queue permissions. The official player plays in its own 16:9 window on each computer, and nothing is retransmitted. The brief's gesture routing is fixed and never offered as a mapping. The queue end stops playback. Real player: playing after 3.9 s; a seek to 60 s read back 63.5 s four seconds later. | No app identity; no two-computer test; no titles or thumbnails in the queue |
| M145 | Dual Feed (P1, conditional) | **Redesigned, not built** | "Focus and Glance" (`DUAL_FEED_015_2.md`): one playing player; an explicit switch each time; the other feed shown as metadata only. | Waits for the identity and a two-computer measurement |
| M146 | Room text chat (P2) | **Complete** | Plain text, at most 300 characters and three lines per second, refused before approval, shown literally, memory only, cleared at session end. | No history by design |
| M147 | Multiplayer reliability (P0) | **Complete** (one computer) | New tests: simultaneous joins, which **found and fixed a race** in which every racer was first told it had joined; the session ending under voice and Watch traffic; revoked shared control. Connectivity is stated plainly in `COOP.md`. | Two computers, Wi-Fi and firewall prompts untested |

---

## Section B: UI/UX 2.0 (M150)

**What changed:**

* Settings 2.0: six categories, searchable.
* Workspace tabs on the left of the top bar.
* The app's own line icons.
* A control strip with progressive disclosure.
* Previous / next previews.
* A Watch layout with a Now playing card.
* Rows that compact in steps instead of cutting words.
* A smaller window minimum: 806 × 476 logical px, down from 846 × 488.
* A permanent accessibility test.

Details: `UI_DESIGN_SYSTEM_015.md` §6.

**Review.** 72 renders: main window, Watch, Diagnostics and Settings; three themes; 100 %
(1920 and 1366 wide), 125 %, 150 %, 175 % and 200 %. Each render is also checked
automatically for cut or squeezed text. The review found five defects, all fixed:

1. Words cut in the top bar and strip at 175 / 200 %.
2. A window minimum wider than a 1920 px screen at 200 %.
3. Watch collapsing vertically at 200 %.
4. A status message overflowing the Short frame.
5. A refresh guard broken in icon-only mode.

It also found the first workspace control indistinguishable from the theme control, which
was redesigned. No cut text remains.

**Performance:**

* no UI stalls during UI operations;
* theme switch 203 ms;
* Diagnostics open 21 ms;
* with Diagnostics, effects and voice running, the app still processes 30.8 frames per
  second at 12.8 ms median latency, with no drops.

**Is this UI genuinely ready to serve as the foundation for Brief 016 and Brief 017?**
**Yes, as a foundation.** The reasons:

* **Structure.** Settings, Diagnostics, the action registry and the outcome bus are the
  places where a new engine plugs in, and none of them needs to be redesigned for it.
* **Consistency.** Layout and visual language are now consistent and hold up from 100 % to
  200 % scaling.
* **Honesty.** Nothing shows features that do not exist.

What it is not:

* **Not validated by a person.** There was no Narrator session and no real 1366×768 panel
  (emulated).
* **CVE 1.0's own diagnostics views do not exist yet.** They should be designed in Brief 017
  with the engine, not invented now.

---

## Section C: Research readiness (M148)

Verified:

* rotation metadata (exact match);
* mirrored front-camera import;
* damaged files refused before anything is created;
* a new `repeated_failures` finding;
* unique-frame counting in recordings and imported videos.

**Measured camera fact.** At night in room light, the laptop camera delivers 30 fps but only
**15 new images per second** (89 of 180 frames are exact repeats). A 60 fps request is
negotiated down to 30. Two independent methods agree (15.1 and 15.2).

The ten-question gate (`CV_RESEARCH_LAB_015.md` §11):

| # | Capability | Answer |
|---|---|---|
| 1 | Several trackers on identical raw frames | Yes. Frames are intra-frame MJPG at quality 95, not sensor data. |
| 2 | 30 vs 60 FPS | **Partly.** Thinning and unique-frame counts work, but 60 fps material must come from the iPhone. |
| 3 | Tracking dropout separate from recognition errors | Yes |
| 4 | Complete motion lifecycle | Yes: phase, candidates, rejection and events for every frame. |
| 5 | Intent against engine decisions | Yes: annotations are separate, and recognition output is never treated as ground truth. |
| 6 | Lightweight temporal models | The data is ready. Training is Brief 016's work; none was done now. |
| 7 | High-resolution eye observations | **Partly.** Laptop eye regions are small; this depends on iPhone material. |
| 8 | Laptop-camera comparisons | Yes |
| 9 | Untouched independent sessions | Yes. H013-01 stays spent. |
| 10 | Offline replay without browser actions | Yes |

**Can Brief 016 begin meaningful Computer Vision Evolution research once the Director
supplies the specified recordings?** **Yes.** With the *Essential* recordings it can study:

* the main complaint (a missed upward stroke whose return is read as Down), frame by frame;
* natural scrolling;
* ordinary-activity false commands;
* evaluation on untouched holdouts.

Questions 2 and 7 need the optional iPhone recordings. Their physical path is prepared but
not verified.

---

## Section D: Director Data Collection Guide (M149)

`DIRECTOR_DATA_COLLECTION_GUIDE_016.md`, regenerated from the protocol code:

* **29 recordings, about 90 minutes and 27 GB** (plus 6.5 GB of optional iPhone video).
  E: has 805 GB free.
* **Priorities.** 12 *Essential* recordings (60 min), 12 *High value* (26 min) and
  5 *Optional* (10 min). Each card names its tier, and collecting only the essential set is
  already useful.
* **Pilot first.** D016-01 alone, then `verify`, then the analysis with `--unique-frames`
  (at least 25 unique fps, otherwise add light), then a look in the annotator. Nothing else
  is recorded until the pilot is right.
* **New card D016-07**: the strokes with the other hand.
* **Paths and import.** Settings 2.0 paths, and `--mirrored` for front-camera iPhone videos.
* **Commands.** The new command forms were run in PowerShell: synthetic camera substitution,
  a generated clip standing in for the iPhone.

---

## Section E: Quality and delivery

| Check | Result |
|---|---|
| Full suite (all but hardware), final code | three runs on the final code: **1084 passed, 0 failed, 1 skipped** each, no warnings (skipped: the opt-in real-YouTube test, run separately and passing) |
| Regression gate (5 configurations) | no regression in all five; byte-identical summaries |
| Hardware (physical webcam) | 5/5 |
| Real YouTube (opt-in live test: speed, Auto Scroll loop, Refresh) | pass |
| Browser directory (Edge + extension) | 29/29 in three of three runs (Brief 015: intermittent failures in 1 of 3) |
| Combined benchmark (real webcam; Diagnostics, effects, voice) | 30.5–30.8 fps, 12.7–13.0 ms median latency, 0 drops, 0 UI stalls in every phase |
| UI review | 72 renders, no cut text after the fixes |
| Accessibility | every control has a spoken name (Qt accessibility interface), including icon-only buttons |
| Lint and format | clean |
| Build | `dist\InteractiveScrolling-0.15.2b1-windows-x64.zip`, 166.3 MB (401 MB unpacked), extension 0.7.0 and the Qt Multimedia plugins inside; unsigned; no clean-machine test |
| Packaged self-test | PASS with an empty data folder: three models verified, hand / segmentation / face inference, TLS certificate, settings and statistics created |

**Defects found and fixed in this brief:**

1. The intermittent browser failures (M137).
2. The simultaneous-join race (M147).
3. The first effect sound freezing the UI for about 1 s (M151).
4. Five UI defects (Section B).
5. A layering violation (`actions` importing `integrations`), caught by the architecture
   test.
6. Server threads ending with WinError 10038 on Windows stops (an intermittent test
   warning).
7. One unnamed control.

**Not available:**

* a second computer;
* a clean machine;
* a signing certificate;
* a person for voice, effects or UI judgement.

Evidence (local; `reports/` and `screenshots/` are never committed):

1. `reports/b152/final_suite1.txt` … `final_suite3.txt`: final full suites
2. `reports/b152/browser_run1.txt` … `browser_run3.txt`: browser directory
3. `reports/b152/gate.txt`: regression gate (five configurations)
4. `reports/b152/combined.json`, `combined_run2.json`: combined benchmark (real webcam)
5. `reports/b152/ui_performance.json`: UI timings
6. `reports/b152/build.log`, `reports/b152/selftest.txt`: build and packaged self-test
7. `screenshots/brief0152/review/`: 72 renders and their `check_*.json` cut-text reports
8. `screenshots/brief0152/before_after/`: the UI defects before and after
9. Hardware (5/5) and live YouTube (pass): console runs in this session

---

## Section F: Technical recommendations

1. **Brief 016 should start with the camera.** Unique frame rate under the Director's real
   light is the first variable to control: 15 unique fps halves the observations of a fast
   flick. The guide's pilot checks it.
2. **Keep the engine behind the registry.** New gestures (Circle, Double Fist) should be
   added as registry entries plus recognizers, so the UI, effects and Auto Scroll follow
   without new wiring.
3. **The identity decides three features.** The Shared Feed, Watch Studio and the Dual Feed
   redesign all wait for it; one decision unblocks all three.
4. **One two-computer session** would validate voice, chat, Watch Studio and the Shared Feed
   at once. The protocol is in `MULTIPLAYER_CONNECTIVITY_015.md` §5.
5. **Keep the UI review script in every brief.** It found five real defects that the tests
   did not.

---

## Section G: Completion decision and next step

| Readiness area | Decision |
|---|---|
| Product features (P0) | **Complete**, except the identity (blocked on the Director) |
| Product features (P1 / P2) | Previews, effects and chat **complete**; Watch Studio a **development feature**; Dual Feed **redesigned, not built** (evidence-based) |
| UI/UX 2.0 | **Complete as a foundation**; human review pending |
| Multiplayer reliability | **Complete on one computer**; two computers pending |
| Research readiness | **Ready** for the Essential recordings; iPhone questions partly |
| Data collection guide | **Ready** |
| Engine freeze | **Respected** |

**Next step:** **no further product run is requested.** The optional items (Dual Feed, Watch
titles) do not justify one. The Director collects the *Essential* recordings, starting with
the pilot, and Brief 016 begins on that data. The identity decision and a two-computer session
can happen in parallel whenever the Director chooses.

---

## Delivery state

* All Brief 015.2 work is committed locally on `main`.
* **The push was not performed.** `git push origin main` was refused by the permission
  system in this environment. It was not retried or worked around.
* `origin/main` is still at `5c13370` (Brief 015), and local `main` is ahead of it. The exact
  HEAD and count: `git log -1 --oneline` and `git rev-list --count origin/main..main`.
* To publish to the private repository, the Director runs `git push origin main` in
  `E:\interactive_scrolling`.
* Nothing was tagged or released, and the repository's visibility was not changed. Git
  identity and configuration are untouched.
