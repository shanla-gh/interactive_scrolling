"""Brief 016A (M157): causal features, grouped validation and model persistence."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from interactive_scrolling.research.features import FEATURES, Example, segment_examples
from interactive_scrolling.research.models import (
    Boosted,
    Forest,
    Logistic,
    RuleSpeed,
    arrays,
    grouped_cv,
)
from interactive_scrolling.research.synthetic_hand import H, W
from interactive_scrolling.research.trajectories import Scenario, render, rhythmic


def frames_of(s: Scenario) -> list[dict]:
    return [
        {
            "t_ns": f.t_ns,
            "w": W,
            "h": H,
            "hands": [{"lm": f.hands[0].landmarks.tolist(), "handedness": "Right"}]
            if f.hands
            else [],
        }
        for f in render(s)
    ]


def test_features_are_causal_truncating_the_future_changes_nothing() -> None:
    """Features at a decision point must not depend on frames after it: cutting the recording
    right after the last decision gives identical features."""
    frames = frames_of(Scenario("t", "t", rhythmic("up", 3)))
    full = segment_examples(frames, "up", "g")
    assert len(full) == 6 and [e.label for e in full] == [1, 0] * 3
    last = full[-1].t_ns
    cut = [f for f in frames if f["t_ns"] <= last]
    truncated = segment_examples(cut, "up", "g")
    assert [e.features for e in truncated[:-1]] == [e.features for e in full[:-1]]


def test_features_never_encode_the_prompt_direction() -> None:
    up = segment_examples(frames_of(Scenario("u", "u", rhythmic("up", 2))), "up", "g")
    down = segment_examples(frames_of(Scenario("d", "d", rhythmic("down", 2))), "down", "g")
    assert len(FEATURES) == len(up[0].features)
    for a, b in zip(up, down, strict=True):
        assert a.label == b.label
        assert np.allclose(a.features, b.features, atol=0.15, rtol=0.15)


def synthetic_examples(n: int = 240) -> list[Example]:
    rng = np.random.default_rng(3)
    out = []
    for i in range(n):
        label = i % 2
        f = rng.normal(size=len(FEATURES))
        f[FEATURES.index("peak_speed")] += 2.0 * label
        f[FEATURES.index("speed_ratio_same_elapsed")] = 1.5 if label else 0.6
        f[FEATURES.index("prev_opposite")] = 1.0
        out.append(Example(tuple(f), label, f"rec{i % 4}", i, "up"))
    return out


@pytest.mark.parametrize("factory", [Logistic, Forest, Boosted, RuleSpeed])
def test_models_learn_a_separable_signal_under_grouped_validation(factory) -> None:  # type: ignore[no-untyped-def]
    res = grouped_cv(synthetic_examples(), factory)
    assert res["accuracy"] > 0.85
    assert {f["group"] for f in res.get("folds", [])} <= {"rec0", "rec1", "rec2", "rec3"}


def test_grouped_validation_never_trains_on_the_held_out_group() -> None:
    seen: list[set[str]] = []
    examples = synthetic_examples()
    groups = arrays(examples)[2]

    class Spy(Logistic):
        def fit(self, x, y):  # type: ignore[no-untyped-def]
            rows = {tuple(r) for r in x}
            seen.append(
                {str(g) for e, g in zip(examples, groups, strict=True) if tuple(e.features) in rows}
            )
            return super().fit(x, y)

    grouped_cv(examples, Spy)
    assert len(seen) == 4 and all(len(s) == 3 for s in seen)


def test_logistic_persists_with_its_feature_list(tmp_path: Path) -> None:
    x, y, _ = arrays(synthetic_examples())
    model = Logistic().fit(x, y)
    path = tmp_path / "m.json"
    model.save(path, {"dataset": "synthetic"})
    loaded = Logistic.load(path)
    assert np.allclose(loaded.proba(x), model.proba(x))
