"""Brief 016A (M156, M158): lifecycle scenarios, movement-level matching, weak labels, guards."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from interactive_scrolling.research.lab import (
    ProductionCandidate,
    match_movements,
    run_scenario,
)
from interactive_scrolling.research.lifecycle import LabEvent, PhaseLifecycle
from interactive_scrolling.research.strokes import label_segment, turning_points
from interactive_scrolling.research.synthetic_hand import H, W
from interactive_scrolling.research.trajectories import (
    Move,
    Scenario,
    TruthMove,
    catalog,
    render,
    rhythmic,
    timeline,
)

ROOT = Path(__file__).resolve().parents[2]
NS = 1_000_000_000


def scenario(name: str) -> Scenario:
    return next(s for s in catalog() if s.name == name)


def test_scenarios_record_their_assumptions_and_render_deterministically() -> None:
    for s in catalog():
        assert s.assumptions and s.description
    s = scenario("rhythmic_up")
    a, b = render(s), render(s)
    assert [f.t_ns for f in a] == [f.t_ns for f in b]
    assert all(
        (fa.hands[0].landmarks == fb.hands[0].landmarks).all() for fa, fb in zip(a, b, strict=True)
    )


def test_truth_timeline_matches_rendered_movement() -> None:
    s = scenario("fast_up")
    frames = render(s)
    stroke = timeline(s)[0]
    during = [f for f in frames if stroke.t0_ns < f.t_ns < stroke.t1_ns]
    assert during and all(f.move == 0 for f in during)
    ys = [f.hands[0].landmarks[8, 1] * H for f in frames]
    assert min(ys) < ys[0] - 0.9 * s.palm_px  # the fingertip went up by about the amplitude


def test_padded_camera_and_dropouts() -> None:
    padded = render(scenario("rhythmic_up_padded"))
    assert sum(f.repeat for f in padded) == len(padded) // 2
    first_repeat = next(i for i, f in enumerate(padded) if f.repeat)
    assert padded[first_repeat].hands is padded[first_repeat - 1].hands
    dropout = render(scenario("dropout_first_stroke"))
    assert any(not f.hands for f in dropout)


def test_match_movements_classifies_each_error() -> None:
    def tm(i: int, kind: str, d: str, t0: float, t1: float) -> TruthMove:
        return TruthMove(i, Move(kind, d, 1.2, t1 - t0), int(t0 * NS), int(t1 * NS))

    moves = [
        tm(0, "stroke", "up", 1.0, 1.2),
        tm(1, "return", "down", 1.25, 1.5),
        tm(2, "stroke", "up", 1.6, 1.8),
        tm(3, "return", "down", 1.85, 2.1),
        tm(4, "partial", "up", 3.0, 3.2),
    ]
    events = [
        LabEvent(int(1.4 * NS), "down"),  # the return of a missed stroke: misread
        LabEvent(int(1.7 * NS), "up", int(1.6 * NS)),  # correct
        LabEvent(int(1.75 * NS), "up"),  # duplicate
        LabEvent(int(3.1 * NS), "up"),  # a partial movement is not a command
        LabEvent(int(5.0 * NS), "left"),  # matches nothing
    ]
    score = match_movements(moves, events)
    assert (score.intended, score.correct, score.missed) == (2, 1, 1)
    assert score.return_misread == 1 and score.duplicates == 1 and score.false_commands == 2
    assert score.phase_lock_run == 1
    assert score.latencies_s == [pytest.approx(0.1)]


def test_production_and_candidate_run_on_identical_frames() -> None:
    s = scenario("rhythmic_up")
    prod = match_movements(timeline(s), run_scenario(s, ProductionCandidate()))
    cand = match_movements(timeline(s), run_scenario(s, PhaseLifecycle()))
    assert prod.intended == cand.intended == 6
    assert prod.correct == 6 and cand.correct == 6


def test_candidate_keeps_the_phase_after_a_pose_lost_first_stroke() -> None:
    """The lifecycle remembers a physical stroke the pose classifier lost (its design goal).
    Synthetic only: on the real development recordings this candidate is worse than
    production (TRACKER/MOTION_LIFECYCLE_RESEARCH_016.md), so it is not promoted."""
    s = scenario("missed_first_up")
    score = match_movements(timeline(s), run_scenario(s, PhaseLifecycle()))
    assert score.correct == 6 and score.return_misread == 0


def test_candidate_skips_short_runs_of_repeated_observations() -> None:
    s = scenario("rhythmic_up_padded")
    candidate = PhaseLifecycle()
    score = match_movements(timeline(s), run_scenario(s, candidate))
    assert candidate.repeats_skipped > 0
    assert score.correct == 6


def test_weak_labels_split_strokes_and_returns() -> None:
    s = Scenario("t", "t", rhythmic("up", 3))
    frames = [
        {
            "t_ns": f.t_ns,
            "w": W,
            "h": H,
            "hands": [{"lm": f.hands[0].landmarks.tolist()}] if f.hands else [],
        }
        for f in render(s)
    ]
    moves = label_segment(frames, "up")
    assert [(m.move.kind, m.move.direction) for m in moves] == [
        ("stroke", "up"),
        ("return", "down"),
    ] * 3
    truth = timeline(s)
    for got, want in zip(moves, truth, strict=True):
        assert abs(got.t0_ns - want.t0_ns) < 0.1 * NS


def test_turning_points_ignore_small_wiggles() -> None:
    import numpy as np

    x = np.array([0, 0.1, 0.05, 1.0, 1.1, 1.05, 0.0, -0.05])
    assert turning_points(x, 0.25) == [0, 4, 7]


def test_lab_refuses_protected_recordings(tmp_path: Path) -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    from cve_lab import ProtectedDataError, guard

    with pytest.raises(ProtectedDataError):
        guard(ROOT / "recordings" / "holdout" / "holdout_H013-01_s13_right.json")
    rec = tmp_path / "session.json"
    rec.write_text("{}")
    (tmp_path / "dataset.json").write_text(
        '{"recordings": [{"id": "session.json", "role": "holdout"}]}'
    )
    with pytest.raises(ProtectedDataError):
        guard(rec)
    guard(tmp_path / "other.json")  # not listed: allowed
