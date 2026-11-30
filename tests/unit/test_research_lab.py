"""Brief 015 (M130-M132): research recorder, reader, replay, annotations, dataset, analysis."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

import numpy as np
import pytest

from interactive_scrolling.research import analysis, augment
from interactive_scrolling.research.annotations import Annotation, AnnotationError, AnnotationStore
from interactive_scrolling.research.dataset import Dataset, DatasetError
from interactive_scrolling.research.recorder import RecorderError, ResearchRecorder
from interactive_scrolling.research.replay import RecordingReader, iter_video, replay, thin


@dataclass
class FakeTracking:
    image_width: int = 320
    image_height: int = 180
    hands: tuple = ()


@dataclass
class FakeFrame:
    image_rgb: np.ndarray
    capture_ns: int
    tracking: FakeTracking = field(default_factory=FakeTracking)
    sample_ns: int | None = None
    completed_ns: int = 0
    inference_ms: float | None = 9.0
    gestures: object = None


def _frames(n: int, t0: int = 1_000_000_000) -> list[FakeFrame]:
    out = []
    for i in range(n):
        img = np.zeros((180, 320, 3), np.uint8)
        img[:, : (i * 7) % 320] = (i * 13) % 255  # every frame distinct
        out.append(FakeFrame(img, t0 + i * 33_333_333))
    return out


def test_recording_needs_consent(tmp_path) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(RecorderError):
        ResearchRecorder(tmp_path, "test", consent_video=False)


def test_recording_is_aligned_verified_and_replayable(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("interactive_scrolling.research.recorder.MIN_FREE_GB", 0.0)
    rec = ResearchRecorder(
        tmp_path, "test", consent_video=True, camera={"fps": 30}, recording_id="r1"
    )
    rec.start()
    frames = _frames(40)
    for f in frames:
        assert rec.submit(f)
    rec.event("marker", label="missed")
    manifest = rec.stop()
    assert manifest["frames_written"] == 40 and manifest["frames_dropped"] == 0
    reader = RecordingReader(tmp_path / "r1")
    check = reader.verify()
    assert check["ok"], check["problems"]
    assert check["written"] == 40 and reader.events[0]["label"] == "missed"
    # The exact frame comes back for a sidecar line (MJPG is lossy: compare loosely).
    rec17 = reader.written[17]
    img = reader.frame(rec17)
    assert img.shape == (180, 320, 3)
    assert abs(float(img.mean()) - float(frames[17].image_rgb.mean())) < 3.0
    reader.close()
    played = list(iter_video(tmp_path / "r1"))
    assert [f.t_ns for f in played] == [f.capture_ns for f in frames]


def test_full_queue_drops_are_recorded_not_misaligned(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("interactive_scrolling.research.recorder.MIN_FREE_GB", 0.0)
    monkeypatch.setattr("interactive_scrolling.research.recorder.QUEUE_FRAMES", 2)
    rec = ResearchRecorder(tmp_path, "test", consent_video=True, recording_id="r2")
    rec.start()
    results = [rec.submit(f) for f in _frames(60)]
    manifest = rec.stop()
    assert manifest["frames_written"] + manifest["frames_dropped"] == 60
    reader = RecordingReader(tmp_path / "r2")
    assert reader.verify()["ok"]
    assert sum(1 for r in reader.frames if r.get("dropped")) == results.count(False)


def test_a_torn_last_line_after_interruption_is_tolerated(tmp_path) -> None:  # type: ignore[no-untyped-def]
    d = tmp_path / "r3"
    d.mkdir()
    (d / "meta.json").write_text("{}", encoding="utf-8")
    (d / "frames.jsonl").write_text('{"id": 0, "capture_ns": 1}\n{"id": 1, "capt', encoding="utf-8")
    reader = RecordingReader(d)
    assert len(reader.frames) == 1
    assert "no manifest" in reader.verify()["problems"][0]


def test_thinning_keeps_the_frame_nearest_each_tick() -> None:
    from interactive_scrolling.research.replay import VideoFrame

    frames = [VideoFrame(i, i * 16_666_667, np.zeros((2, 2, 3), np.uint8)) for i in range(60)]
    kept = list(thin(iter(frames), fps=30))
    assert 29 <= len(kept) <= 31
    assert len(list(thin(iter(frames), drop=0.5))) < 45


def test_replay_runs_the_tracker_without_any_dispatch() -> None:
    from interactive_scrolling.research.replay import VideoFrame

    class NoHands:
        calls = 0

        def process(self, image, t_ms):  # type: ignore[no-untyped-def]
            NoHands.calls += 1
            return ()

    frames = [
        VideoFrame(i, 10**9 + i * 33_000_000, np.zeros((180, 320, 3), np.uint8)) for i in range(10)
    ]
    out = replay(iter(frames), NoHands)
    assert NoHands.calls == 10 and len(out) == 10 and out[0]["hands"] == []


def test_annotations_are_separate_and_validated(tmp_path) -> None:  # type: ignore[no-untyped-def]
    store = AnnotationStore(tmp_path)
    a = store.add(Annotation(10, 20, "intended_up", "imperfect"))
    with pytest.raises(AnnotationError):
        store.add(Annotation(10, 20, "swipe_sideways"))
    store.save()
    again = AnnotationStore(tmp_path)
    assert again.items[0].id == a.id and again.items[0].cls == "imperfect"
    again.update(a.id, label="natural_return")
    assert again.at(15)[0].label == "natural_return"


def test_dataset_split_and_holdout_protection(tmp_path) -> None:  # type: ignore[no-untyped-def]
    for name in ("s1a", "s1b", "h1"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "frames.jsonl").write_text(name, encoding="utf-8")
    ds = Dataset(tmp_path)
    ds.register("s1a", "development", group="session1")
    with pytest.raises(DatasetError):  # one session group must not span two roles
        ds.register("s1b", "holdout", group="session1")
    ds.register("h1", "holdout", group="session2")
    assert ds.development_paths() == [tmp_path / "s1a"]
    with pytest.raises(DatasetError):
        ds.open_holdout("h1", "", "")
    ds.open_holdout("h1", "abc123", "cfg1")
    with pytest.raises(DatasetError):  # a second, different candidate: no longer independent
        ds.open_holdout("h1", "def456", "cfg2")
    from interactive_scrolling.research.dataset import holdout_of

    assert holdout_of(tmp_path / "h1") and not holdout_of(tmp_path / "s1a")
    ds.register("h1", "development", group="session2")  # a spent holdout may be demoted ...
    with pytest.raises(DatasetError):  # ... but never becomes independent again
        ds.register("h1", "holdout", group="session2")
    (tmp_path / "h1" / "frames.jsonl").write_text("changed", encoding="utf-8")
    assert Dataset(tmp_path).verify("h1") == ["changed since registration: frames.jsonl"]


def test_mirror_augmentation_transforms_labels_and_hands() -> None:
    rec = [{"capture_ns": 0, "hands": [{"lm": [[0.2, 0.5, 0.0]] * 21, "handedness": "Right"}]}]
    out, labels = augment.mirror(
        rec, ["intended_left", "intended_up", "circle_cw", "double_fist_right"]
    )
    assert labels == ["intended_right", "intended_up", "circle_ccw", "double_fist_left"]
    assert out[0]["hands"][0]["handedness"] == "Left"
    assert out[0]["hands"][0]["lm"][0][0] == pytest.approx(0.8)
    assert out[0]["augmented"] == ["mirror"] and rec[0]["hands"][0]["handedness"] == "Right"
    with pytest.raises(augment.AugmentError):
        augment.guard({"role": "holdout"})


def _engine(t: float, events=(), rejection=None):  # type: ignore[no-untyped-def]
    return {
        "capture_ns": int(t * 1e9),
        "hands": [{"lm": [[0.5, 0.5, 0.0]] * 21, "handedness": "Right"}],
        "engine": {
            "track": 1,
            "handedness": "Right",
            "candidates": [],
            "rejection": rejection,
            "events": [{"gesture": g, "decision_s": d} for g, d in events],
        },
    }


def test_analysis_flags_the_missed_up_then_down_pattern_and_scores_intent() -> None:
    records = [
        _engine(
            1.0,
            rejection={
                "gesture": "index_swipe_up",
                "code": "pose",
                "reason": "pose not held",
                "measured": 0.3,
                "required": 0.5,
            },
        ),
        _engine(1.6, events=[("index_swipe_down", 0.0)]),
        _engine(2.4, rejection={"gesture": "index_swipe_up", "code": "return", "reason": "return"}),
        _engine(3.2, rejection={"gesture": "index_swipe_up", "code": "return", "reason": "return"}),
        _engine(4.0, events=[("index_swipe_down", 0.45)]),
    ]
    kinds = [f["kind"] for f in analysis.suspicious(records)]
    assert "missed_then_opposite" in kinds
    assert "suppressed_series" in kinds and "slow_decision" in kinds
    notes = [
        Annotation(int(0.9e9), int(1.2e9), "intended_up"),
        Annotation(int(1.4e9), int(1.8e9), "natural_return"),
    ]
    scored = analysis.score(records, notes)
    assert scored["totals"]["missed"] == 1 and scored["totals"]["return_commands"] == 1


def test_recorder_does_not_block_when_the_writer_is_slow(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("interactive_scrolling.research.recorder.MIN_FREE_GB", 0.0)
    rec = ResearchRecorder(tmp_path, "test", consent_video=True, recording_id="r4")
    rec.start()
    t0 = time.perf_counter()
    for f in _frames(200):
        rec.submit(f)
    assert time.perf_counter() - t0 < 0.5  # submit never waits for the disk
    rec.stop()
    assert json.loads((tmp_path / "r4" / "manifest.json").read_text())["frames_written"] > 0


def test_annotator_labels_without_touching_the_recording(tmp_path, monkeypatch, qtbot) -> None:  # type: ignore[no-untyped-def]
    from interactive_scrolling.research.annotator import Annotator

    monkeypatch.setattr("interactive_scrolling.research.recorder.MIN_FREE_GB", 0.0)
    rec = ResearchRecorder(
        tmp_path, "test", consent_video=True, recording_id="ra", clock=lambda: 1_100_000_000
    )
    rec.start()
    for f in _frames(30):
        rec.submit(f)
    rec.event("prompt", label="intended_up", text="Swipe up")
    rec.stop()
    before = (tmp_path / "ra" / "frames.jsonl").read_bytes()
    w = Annotator(tmp_path / "ra")
    qtbot.addWidget(w)
    w.slider.setValue(5)
    w.set_in()
    w.slider.setValue(20)
    w.set_out()
    w.label.setCurrentText("intended_up")
    w.add()
    w.import_prompts()
    assert w.list.count() == 2
    assert {a.cls for a in AnnotationStore(tmp_path / "ra").items} == {"verified", "ambiguous"}
    assert (tmp_path / "ra" / "frames.jsonl").read_bytes() == before
    w.close()


def test_manifest_is_written_after_the_writer_stopped_by_itself(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("interactive_scrolling.research.recorder.MIN_FREE_GB", 0.0)
    rec = ResearchRecorder(tmp_path, "test", consent_video=True, recording_id="r5")
    rec.start()
    for f in _frames(5):
        rec.submit(f)
    rec.running = False  # what the writer does on low disk space or a write error
    rec.error = "stopped: free disk space fell below the safety margin"
    manifest = rec.stop()
    assert manifest and manifest["error"] == rec.error
    assert (tmp_path / "r5" / "manifest.json").is_file()
    assert rec.stop() is manifest  # exactly once


def _live(tmp_path, monkeypatch, now):  # type: ignore[no-untyped-def]
    from interactive_scrolling.research.session import LiveResearchSession

    monkeypatch.setattr("interactive_scrolling.research.recorder.MIN_FREE_GB", 0.0)
    return LiveResearchSession(tmp_path, clock=lambda: now[0])


def test_live_session_needs_consent_and_records_actions_and_markers(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    now = [100.0]
    live = _live(tmp_path, monkeypatch, now)
    with pytest.raises(RecorderError):
        live.start(consent=False)
    assert not live.active and not list(tmp_path.iterdir())
    path = live.start(consent=True, max_minutes=10, camera={"fps": 30, "size": [320, 180]})
    for f in _frames(10):
        live.observe(f)
    event = type("E", (), {"gesture": "index_swipe_up", "timestamp_ns": 1_100_000_000})()
    fields = {
        "record_id": "a1",
        "event": event,
        "action": "next",
        "mode": "live",
        "status": "completed",
        "reason": "",
        "source": "local",
        "created_ns": 1,
        "dispatched_ns": 2,
        "completed_ns": 3,
        "detail": "https://private",
        "extra": {},
    }
    live.on_action(type("R", (), fields)())
    assert live.mark("missed") and not live.mark("bogus")
    assert live.poll() is None
    result = live.stop("stopped by you")
    assert result["frames_written"] == 10 and not live.active
    reader = RecordingReader(path)
    kinds = [e["kind"] for e in reader.events]
    assert kinds[0] == "protocol" and "action" in kinds and "marker" in kinds
    action = next(e for e in reader.events if e["kind"] == "action")
    assert action["gesture_ns"] == 1_100_000_000 and "detail" not in action
    assert "https://private" not in (path / "events.jsonl").read_text(encoding="utf-8")
    assert Dataset(tmp_path).recordings[path.name]["role"] == "development"


def test_live_session_stops_at_its_length_limit(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    now = [0.0]
    live = _live(tmp_path, monkeypatch, now)
    live.start(consent=True, max_minutes=10)
    now[0] = 599.0
    assert live.poll() is None
    now[0] = 600.0
    assert live.poll() == "length limit reached"
    with pytest.raises(RecorderError):
        _live(tmp_path, monkeypatch, now).start(consent=True, max_minutes=7)
    live.stop("length limit reached")


def test_blocking_submit_waits_for_the_writer_but_not_for_a_stopped_one(
    tmp_path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr("interactive_scrolling.research.recorder.MIN_FREE_GB", 0.0)
    monkeypatch.setattr("interactive_scrolling.research.recorder.QUEUE_FRAMES", 2)
    rec = ResearchRecorder(tmp_path, "test", consent_video=True, recording_id="r6")
    rec.start()
    assert all(rec.submit(f, block=True) for f in _frames(40))  # import: nothing dropped
    assert rec.stop()["frames_written"] == 40
    stalled = ResearchRecorder(tmp_path, "test", consent_video=True, recording_id="r7")
    stalled.start()
    stalled._stop.set()  # the writer goes away ...
    stalled._thread.join(5)
    for f in _frames(3):  # ... the queue fills ...
        stalled.submit(f)
    stalled.running = False
    t0 = time.perf_counter()
    assert stalled.submit(_frames(1)[0], block=True) is False  # ... and a blocked submit returns
    assert time.perf_counter() - t0 < 2.0


def test_live_session_can_be_an_independent_holdout_with_a_fresh_id(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from interactive_scrolling.research.dataset import holdout_of

    now = [0.0]
    live = _live(tmp_path, monkeypatch, now)
    with pytest.raises(RecorderError):  # a holdout needs its own id
        live.start(consent=True, role="holdout")
    with pytest.raises(RecorderError):
        live.start(consent=True, role="holdout", recording_id="../escape")
    with pytest.raises(RecorderError):
        live.start(consent=True, role="training")
    path = live.start(consent=True, role="holdout", recording_id="H016-05")
    assert path.name == "H016-05"
    live.observe(_frames(1)[0])
    live.stop("stopped by you")
    assert Dataset(tmp_path).recordings["H016-05"]["role"] == "holdout"
    assert holdout_of(path)
    with pytest.raises(RecorderError):  # never reuse an id
        live.start(consent=True, role="holdout", recording_id="H016-05")


def test_repeated_failures_are_flagged_only_without_a_success_between() -> None:
    """Brief 015.2 (CP 148.5)."""
    up = {"gesture": "index_swipe_up", "code": "too_short", "reason": "short"}
    records = [_engine(t, rejection=up) for t in (1.0, 1.6, 2.2)]
    assert "repeated_failures" in [f["kind"] for f in analysis.suspicious(records)]
    broken = [
        _engine(1.0, rejection=up),
        _engine(1.3, events=[("index_swipe_up", 0.1)]),
        _engine(1.6, rejection=up),
        _engine(2.2, rejection=up),
    ]
    assert "repeated_failures" not in [f["kind"] for f in analysis.suspicious(broken)]


def test_unique_frames_count_repeated_images() -> None:
    """Brief 015.2 (CP 148.2): a nominal 60 fps that repeats every other frame is 30 unique."""
    import numpy as np

    rng = np.random.default_rng(1)
    frames = []
    for i in range(60):
        if i % 2 == 0:
            image = rng.integers(0, 255, (90, 160, 3), dtype=np.uint8)
        frames.append((int(i * 1e9 / 60), image))
    out = analysis.unique_frames(frames)
    assert out["frames"] == 60 and out["repeated"] == 30
    assert round(out["delivered_fps"]) == 60 and round(out["unique_fps"]) == 30
