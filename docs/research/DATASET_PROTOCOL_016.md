# Dataset protocol for Computer Vision Evolution (Brief 016)

Status: **protocol, prepared in Brief 015.** No data exists yet. This document fixes the
rules *before* any recording is made, so that no evaluation rule can be bent to fit a result
afterwards. The practical steps for the Director are in `DIRECTOR_DATA_COLLECTION_GUIDE_016.md`.
The tools are described in `CV_RESEARCH_LAB_015.md`.

## 1. Questions the data must answer

1. Why does the current motion engine miss or reverse strokes (the phase lock), and how
   often does it happen in natural use rather than in prompted sessions?
2. Does a candidate engine (Brief 016) recognize intended strokes better, **without** more
   commands during natural returns or ordinary activity?
3. Can circles and double fists be recognized from real hands, and do they collide with
   existing gestures (arbitration)?
4. How accurate is gaze in each of the nine screen regions, across distance, lighting and
   head motion, after an independent calibration?
5. Does a better camera (iPhone, 60 fps) materially help, or is the 30 fps laptop camera
   enough?

## 2. Roles and independence

| Role | Use | May be inspected | Session |
|---|---|---|---|
| **development** | understanding failures, designing candidates, tuning | freely | A (day 1) and the optional iPhone recordings |
| **validation** | choosing between candidates, checking overfitting to development | aggregate results; clips only for a failure that is already found | B (day 2) |
| **holdout** (independent evaluation) | one final measurement of one frozen candidate | **no**: not watched, annotated or analysed before the freeze | C (day 3) |

Rules:

* **A session group never spans two roles.** The group is the recording day (`YYYYMMDD`),
  the default of every tool. Sessions A, B and C are therefore recorded on **three
  different days**. Recordings of one sitting share light, posture, fatigue and habits;
  splitting them across roles would leak information into the evaluation. `dataset.py`
  refuses a mixed group.
* **Fresh holdout ids** `H016-01` … `H016-G2`. The tools refuse a registered holdout. The
  legacy `recordings/holdout/…` files, including **H013-01, which is spent**, are refused too.
* **Opening a holdout** requires the frozen candidate's commit and configuration hash
  (`research_dataset_015.py open-holdout`). A second, different candidate is refused: the
  holdout is then spent and stays spent.
* **Annotating a holdout** happens only after the freeze. Ideally the Director annotates it
  without seeing the engine's output. The tool always shows the engine; a blind mode is a
  Brief 016 addition, and an open item.
* **Never select recordings by how well the engine did.** Retakes are allowed only for
  technical failures (camera, framing, wrong protocol, interrupted recording). The failed
  take is kept and labelled `capture_failure`, never deleted.

## 3. What is requested, and why that much

### Motion (prompted, Test Mode: recognized but never dispatched)

| Protocol | Content | Intended strokes per take |
|---|---|---|
| P01 (96 s) | up strokes with natural returns: normal, flicks, slow, rhythmic | 24 up |
| P02 (86 s) | down strokes and rhythm, left, right | 12 down, 5 left, 5 right |
| P03 (105 s) | up then deliberate down, missed-stroke recovery, entering the frame, occlusion, leaving | 15 up, 4 deliberate down, 4 half-hearted |
| P04 (136 s) | whole hand, two distances, two amplitudes, relaxed strokes | 26 up, 9 down |
| P05 (182 s) | open palm, half-heart, finger and whole-hand circles both ways, double fist each hand, casual opening and closing | 4 + 4 + 14 circles + 8 double fists |
| P06 (107 s) | arbitration conflicts | 3–4 per case |

Sizes. With *n* intended strokes, the 95 % Wilson interval of a recognition rate is:

| *n* | observed 90 % | observed 75 % |
|---|---|---|
| 12 | 65–99 % | 47–91 % |
| 24 | 74–98 % | 55–88 % |
| 39 | 76–96 % | 59–85 % |
| 60 | 80–95 % | 63–84 % |

So **one** prompted take per protocol already separates a good engine (≥ 90 %) from a
poor one (≤ 75 %) for up strokes. Two takes (validation and holdout) bring down strokes to
about that level. Twenty-four strokes alone cannot separate 88 % from 92 %: small
differences between candidates need the natural sessions and more data over time, and the
report must say so. Taking more prompted takes in one sitting would add correlated
repetitions, not independent evidence.

The holdout takes P01, P02, P03 and P05: 39 up, 16 down, 10 horizontal strokes, the static
gestures and the new candidates. P04 and P06 are design material (development) and are
repeated in validation only where time allows.

### Natural use

* **S01, live, 10 minutes per session (development and holdout).** This is real Shorts
  viewing in Live mode, with the app's research recording. The person moves however they
  naturally do; the engine is not to be accommodated. Every action and its outcome is
  recorded, and missed or wrong commands are marked with Ctrl+Alt+M / W / U.
* Live S01 is **natural use with real consequences**. A wrong command really moves the
  feed, and that changes what the person does next. Prompted P-protocols are **controlled
  observations in Test Mode**. The two are reported separately and never pooled.
* Five to ten minutes of active scrolling gives about 60–150 natural strokes per session,
  which is enough to measure the phase-lock rate in real use. Longer sessions add fatigue,
  which is worth studying, but not now.

### Negative activity (N01)

The upper 95 % bound on false recognitions when *none* occur in *T* minutes of independent
negative activity is 3 / *T* events per minute (the rule of three):

| Minutes without a false event | 95 % upper bound |
|---|---|
| 10 | 18 per hour |
| 20 | 9 per hour |
| 60 | 3 per hour |
| 180 | 1 per hour |

Requested: development 10 min, validation 5 min, **holdout 20 min** (two takes of 10 min:
one with hands busy in view, one mostly without visible hands). Twenty minutes can
demonstrate "fewer than about 9 false events per hour", which is enough to reject a bad
candidate but **not** enough to prove the product target (well under one per hour). That
needs about three hours of independent negative exposure. The report must say that a
20-minute result does not establish product-level false-recognition rates. Gathering
hours of natural, consented negative data (for example recordings of whole sessions over
weeks) is a Brief 017 question.

### Gaze

* **G01** (80 s): nine targets with a still head (spatial accuracy), then the same nine
  with a moving head (robustness).
* **G02** (71 s): nine targets at a larger distance, looking away, fixating the centre
  while turning the head, eyes closed, looking at the screen outside the video.
* Development G01 + G02 in room light. Validation G01 under a desk lamp in the evening
  (lighting). **Holdout H016-G1 / G2 after a fresh calibration** in the app, never used to
  fit anything: this is the independent calibration evaluation.
* Each target is shown about 4.4 s (≈ 130 frames). Per region, the first 0.8 s after a
  target moves is excluded as saccade and settling time, a rule fixed here in advance.
* Natural viewing (S01) shows gaze *behaviour and stability*; it has **no** spatial ground
  truth and is never reported as accuracy.

### iPhone (optional)

The iPhone is **not** required. If the Director wants the comparison, the phone records
P01, P05 and G01 natively (1080p, 60 fps) *in the same sitting* as the laptop takes. A
clap at the start (motion) or the protocol's white sync flash (gaze) aligns the two
videos. The phone files are imported with `research_import_015.py` as development data of
that day. Laptop-only data is a complete dataset; the iPhone adds one comparison.

## 4. Labels

* The taxonomy is `annotations.LABELS`; the classes are `verified`, `imperfect`,
  `negative`, `ambiguous` and `capture_failure`.
* Prompted steps become **drafts** (`ambiguous`, source `prompt`), which the annotator
  confirms or corrects. A prompt states what was *asked*, not what was *done*.
* **Natural returns are labelled** (`natural_return`), not left implicit. A command during
  a labelled natural return is a return error, the central failure of the current engine.
* **The engine's events are never ground truth.** Suspicious moments help find clips; the
  label comes from looking at the hand.
* Annotation order: development first, to settle the labelling rules (written into this
  document's change log before validation is labelled); then validation; the holdout only
  after the freeze.

## 5. Metrics fixed in advance

For each role, prompted and natural reported separately, each split by direction:

| Metric | Definition (from `analysis.score`) |
|---|---|
| recognition rate | intended strokes (labels of class `verified` or `imperfect`) with a matching event between 0.6 s before the label's start and 0.6 s after its end (`MATCH_PAD_S`; decisions arrive up to about 0.53 s late) / intended strokes |
| wrong-direction rate | intended strokes with an opposite event / intended strokes |
| return errors | commands inside a labelled `natural_return` |
| false events in activity | commands inside `ordinary_activity`, per hour of activity |
| duplicates | extra matching events for one stroke |
| decision delay | median and p95 of `decision_s` |
| natural-session outcome | actions dispatched, rejected and marked wrong or missed by the person |

Gaze: median and p90 angular or screen error per region and condition; share of frames with
a valid estimate; look-away and eye-closure detection rates; no accuracy figure from
natural viewing.

Comparisons between candidates use paired results on the same frames (replay). A
difference counts only when it holds on validation and is not within the interval of §3.

## 6. Augmentation and derived data

* Augmentation (`augment.py`: mirror, time scale, spatial scale, jitter, frame drop) is for
  development data only. It is labelled `augmented` and refused on holdout data.
* Augmented or synthetic data is never reported as human evidence.
* No production recognition uses derived features or trained models before a Brief
  authorises it (Brief 015 rule; Brief 016 decides).

## 7. Storage and handling

* About 0.3 GB per minute at 720p30, measured. The whole plan needs about 27 GB laptop-only
  (88 minutes of recording), plus about 10 GB with the optional iPhone takes. Recordings go to
  `E:\interactive_scrolling\research_recordings` (E: has about 800 GB free; C: about
  20 GB, so not C:).
* Never committed, uploaded or shared. Deleting a recording is the Director's decision,
  never automatic.
* The data shows the Director's face. No face identification or biometric matching is done.
