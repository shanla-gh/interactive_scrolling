"""Computer Vision Engine (CVE 1.0, Brief 016A).

The CVE is the composition of the application's perception and interpretation modules behind
one boundary that never acts on the outside world:

* **Shared camera & perception layer**: camera capture, frame distribution and the frame truth
  (delivered versus unique frames, timing) - ``core.pipeline`` and ``cve.camera_truth``;
* **Hand perception**: the hand landmark tracker and the per-frame hand stage shared by the live
  pipeline and offline replay - ``cve.hand_stage`` around ``vision.hand_tracker``;
* **Motion & gesture intelligence**: ``motion`` and ``gestures`` (the production recognizers,
  unchanged);
* **Face & head perception** (optional, own schedule): the face-landmark worker;
* **Gaze intelligence** (optional): ``gaze``; it consumes face results on its own schedule;
* **Segmentation** (optional, presentation only).

The CVE emits observations and gesture events. Turning an event into a product action
(permissions, playback, browser commands, acknowledgements) is the Action Router's job
(``actions``); ``tests/unit/test_architecture.py`` forbids this package from importing
``actions``, ``integrations``, ``storage`` or ``ui``.
See ``docs/architecture/CVE_ARCHITECTURE_016.md``.
"""
