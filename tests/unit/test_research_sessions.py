"""Brief 016A (M164): D016 research sessions are readable by the research lab."""

from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np
import pytest

from interactive_scrolling.research.features import segment_examples
from interactive_scrolling.research.protocols import PROTOCOLS
from interactive_scrolling.research.recorder import ResearchRecorder
from interactive_scrolling.research.sessions import (
    TASKS,
    ProtectedSessionError,
    load_session,
    task_of,
)
from interactive_scrolling.research.strokes import label_segment
from interactive_scrolling.research.synthetic_hand import H, W
from interactive_scrolling.research.trajectories import Scenario, render, rhythmic


@dataclass
class _Tracking:
    image_width: int
    image_height: int
    hands: tuple = ()


@dataclass
class _Frame:
    image_rgb: np.ndarray
    capture_ns: int
    tracking: _Tracking
    sample_ns: int | None = None
    completed_ns: int = 0
    inference_ms: float | None = 9.0
    gestures: object = None
    repeat: bool = False


def test_every_protocol_label_has_a_scoring_task() -> None:
    labels = {s.label for p in PROTOCOLS.values() for s in p.steps}
    labels |= {"ordinary_activity", "natural_session"} & set(TASKS)
    missing = sorted(lab for lab in labels if lab not in TASKS)
    assert missing == []
    assert task_of("ambiguous").kind == "excluded"
    with pytest.raises(KeyError):
        task_of("a_label_nobody_defined")


def _record_session(tmp_path, monkeypatch, recording_id: str = "D016-01"):  # type: ignore[no-untyped-def]
    monkeypatch.setattr("interactive_scrolling.research.recorder.MIN_FREE_GB", 0.0)
    # The recorder drops instead of blocking when its queue is full; this test submits
    # faster than real time, so the queue holds the whole clip.
    monkeypatch.setattr("interactive_scrolling.research.recorder.QUEUE_FRAMES", 1000)
    clock = {"t": 0}
    rec = ResearchRecorder(
        tmp_path,
        "test",
        consent_video=True,
        camera={"fps": 30},
        recording_id=recording_id,
        clock=lambda: clock["t"],
    )
    rec.start()
    synthetic = render(Scenario("s", "s", rhythmic("up", 3)))
    image = np.zeros((90, 160, 3), np.uint8)
    prompt_at = synthetic[10].t_ns
    for i, f in enumerate(synthetic):
        if f.t_ns >= prompt_at and clock["t"] < prompt_at:
            clock["t"] = prompt_at
            rec.event("prompt", label="intended_up", text="swipe up", seconds=5, step=0)
        img = image.copy()
        img[0, 0] = i % 255  # distinct frames
        assert rec.submit(_Frame(img, f.t_ns, _Tracking(W, H, f.hands), repeat=f.repeat))
    rec.stop()
    return tmp_path / recording_id, synthetic, prompt_at


def test_a_recorded_session_becomes_lab_frames(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    directory, synthetic, prompt_at = _record_session(tmp_path, monkeypatch)
    _, frames = load_session(directory)
    assert len(frames) == len(synthetic)
    before = [f for f in frames if f["t_ns"] < prompt_at]
    during = [f for f in frames if f["t_ns"] >= prompt_at]
    assert {f["label"] for f in before} == {"setup"} and {f["segment"] for f in before} == {-1}
    assert {f["label"] for f in during} == {"intended_up"} and {f["segment"] for f in during} == {0}
    # The video file number is kept apart from the prompt number.
    assert all(f["video_segment"] == 0 for f in frames)
    # Landmarks survive the round trip closely enough for movement labels and features.
    moves = label_segment(during, "up")
    assert [m.move.kind for m in moves] == ["stroke", "return"] * 3
    examples = segment_examples(during, "up", "D016-01")
    assert [e.label for e in examples] == [1, 0] * 3


def test_holdout_sessions_are_refused(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    directory, _, _ = _record_session(tmp_path, monkeypatch, recording_id="H016-01")
    (tmp_path / "dataset.json").write_text(
        json.dumps({"recordings": {"H016-01": {"role": "holdout", "group": "20261215"}}}),
        encoding="utf-8",
    )
    with pytest.raises(ProtectedSessionError):
        load_session(directory)


def test_the_lab_scores_a_recorded_session(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    from cve_lab import run_sessions

    directory, _, _ = _record_session(tmp_path, monkeypatch)
    result = run_sessions([directory], ["production", "phase_lifecycle"], "recorded")
    assert result["sessions"][0]["id"] == "D016-01"
    for name in ("production", "phase_lifecycle"):
        moves = result["recorded"][name]["movements"]
        assert moves["intended"] == 3 and moves["correct"] == 3


def test_manifest_reports_unique_fps_so_a_padding_camera_cannot_pass_the_fps_check(
    tmp_path, monkeypatch
) -> None:  # type: ignore[no-untyped-def]
    """Brief 016A: the guide accepted a recording on the delivered rate alone; a camera that
    repeats every other frame delivers 30 fps but only 15 new images."""
    monkeypatch.setattr("interactive_scrolling.research.recorder.MIN_FREE_GB", 0.0)
    monkeypatch.setattr("interactive_scrolling.research.recorder.QUEUE_FRAMES", 1000)
    rec = ResearchRecorder(
        tmp_path, "test", consent_video=True, camera={"fps": 30}, recording_id="D016-00"
    )
    rec.start()
    image = np.zeros((90, 160, 3), np.uint8)
    period = 1_000_000_000 // 30
    for i in range(61):  # 2.0 s at 30 fps
        frame = _Frame(image, 1_000_000_000 + i * period, _Tracking(W, H), repeat=i % 2 == 1)
        assert rec.submit(frame)
    manifest = rec.stop()
    assert manifest["measured_fps"] == pytest.approx(30.0, abs=0.1)
    assert manifest["repeated_frames"] == 30
    assert manifest["unique_fps"] == pytest.approx(15.0, abs=0.1)


def _record_prompts(tmp_path, monkeypatch, steps, recording_id: str = "D016-05"):  # type: ignore[no-untyped-def]
    """Record ``steps`` = [(label, text, frames)] where frames are lab ``(t_ns, hands, w, h)``
    tuples; each step's clock restarts after the previous one."""
    monkeypatch.setattr("interactive_scrolling.research.recorder.MIN_FREE_GB", 0.0)
    monkeypatch.setattr("interactive_scrolling.research.recorder.QUEUE_FRAMES", 5000)
    clock = {"t": 0}
    rec = ResearchRecorder(
        tmp_path,
        "test",
        consent_video=True,
        camera={"fps": 30},
        recording_id=recording_id,
        clock=lambda: clock["t"],
    )
    rec.start()
    image = np.zeros((90, 160, 3), np.uint8)
    offset, n = 1_000_000_000, 0
    for k, (label, text, frames) in enumerate(steps):
        base = frames[0][0]
        clock["t"] = offset
        rec.event("prompt", label=label, text=text, seconds=5, step=k)
        for t_ns, hands, w, h in frames:
            img = image.copy()
            img[0, 0] = n % 255
            n += 1
            assert rec.submit(_Frame(img, offset + t_ns - base, _Tracking(w, h, tuple(hands))))
        offset += frames[-1][0] - base + 100_000_000
    rec.stop()
    return tmp_path / recording_id


def _lab_scripts():  # type: ignore[no-untyped-def]
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))


def test_prompts_carry_the_requested_repetitions(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from interactive_scrolling.research.sessions import session_prompts

    synthetic = render(Scenario("s", "s", rhythmic("up", 2)))
    frames = [(f.t_ns, f.hands, W, H) for f in synthetic]
    directory = _record_prompts(
        tmp_path,
        monkeypatch,
        [
            ("ordinary_activity", "Use the mouse as usual.", frames),
            ("intended_up", "Swipe UP. 2 times.", frames),
        ],
        recording_id="D016-01",
    )
    prompts = session_prompts(directory)
    assert [(p["segment"], p["label"], p["repetitions"]) for p in prompts] == [
        (0, "ordinary_activity", None),
        (1, "intended_up", 2),
    ]


def test_session_examples_match_the_segment_examples(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from interactive_scrolling.research.features import session_examples

    directory, _, _ = _record_session(tmp_path, monkeypatch)
    _, frames = load_session(directory)
    examples = session_examples(frames, "D016-01")
    assert [e.label for e in examples] == [1, 0] * 3
    during = [f for f in frames if f["label"] == "intended_up"]
    expected = segment_examples(during, "up", "D016-01")
    assert [e.features for e in examples] == [e.features for e in expected]


def test_double_fist_lab_counts_per_prompt_on_a_recorded_session(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _lab_scripts()
    from cve_lab import prompt_events, prompt_summary
    from hand_state_lab_016 import clip
    from interactive_scrolling.research.hand_state import DoubleFistRecognizer, HandStateParams
    from interactive_scrolling.vision.landmarks import Handedness

    swipes = render(Scenario("s", "s", rhythmic("up", 3)))
    directory = _record_prompts(
        tmp_path,
        monkeypatch,
        [
            ("double_fist_right", "Double fist, RIGHT hand. 1 times.", clip(Handedness.RIGHT, 0.3)),
            ("double_fist_left", "Double fist, LEFT hand. 1 times.", clip(Handedness.LEFT, 0.3)),
            ("intended_up", "Swipe UP. 3 times.", [(f.t_ns, f.hands, W, H) for f in swipes]),
        ],
    )
    wanted = {"double_fist_right": "double_fist_right", "double_fist_left": "double_fist_left"}
    rows = prompt_events([directory], lambda: DoubleFistRecognizer(HandStateParams()))
    per = prompt_summary(rows, wanted)
    assert per["double_fist_right"] == {
        "prompts": 1,
        "asked": 1,
        "found": 1,
        "other": 0,
        "unexpected": 0,
    }
    assert per["double_fist_left"] == {
        "prompts": 1,
        "asked": 1,
        "found": 1,
        "other": 0,
        "unexpected": 0,
    }
    assert per["intended_up"]["unexpected"] == 0 and per["intended_up"]["asked"] == 3


def test_event_labs_refuse_holdout_sessions(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    _lab_scripts()
    from cve_lab import prompt_events

    directory, _, _ = _record_session(tmp_path, monkeypatch, recording_id="H016-01")
    (tmp_path / "dataset.json").write_text(
        json.dumps({"recordings": {"H016-01": {"role": "holdout", "group": "20261215"}}}),
        encoding="utf-8",
    )
    with pytest.raises(ProtectedSessionError):
        prompt_events([directory], lambda: None)
