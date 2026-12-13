"""Small temporal classifiers and grouped validation (Brief 016A, M157).

Model families (chosen for low latency, small data, Windows deployment and no new dependency):

* ``RuleSpeed``: the Brief 014 rule - a movement is a stroke when it is at least as fast as the
  previous opposite movement over the same time (the production arbiter's comparison);
* ``RuleOrder``: temporal order only - the first movement after a rest is the stroke, then
  alternate (the production assumption);
* ``Logistic``: L2-regularised logistic regression (numpy, Newton steps), interpretable weights;
* ``Forest`` and ``Boosted``: OpenCV's random forest (``cv2.ml.RTrees``) and boosted trees
  (``cv2.ml.Boost``), already shipped with ``opencv-contrib-python``.

Inference cost is microseconds per decision for every family. Models persist as JSON (logistic)
or OpenCV's own format plus a JSON sidecar with the feature list and training manifest.

``grouped_cv`` holds out one group (recording) at a time; no example of the held-out recording is
used for training, standardisation or threshold choice.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from interactive_scrolling.research.features import FEATURES, Example


class Model:
    name = "model"

    def fit(self, x: np.ndarray, y: np.ndarray) -> Model:
        return self

    def proba(self, x: np.ndarray) -> np.ndarray:
        raise NotImplementedError


class RuleSpeed(Model):
    name = "rule: faster than previous"

    def proba(self, x: np.ndarray) -> np.ndarray:
        i = FEATURES.index("speed_ratio_same_elapsed")
        opp = FEATURES.index("prev_opposite")
        stroke = (x[:, opp] < 0.5) | (x[:, i] >= 1.0)
        return stroke.astype(float)


class RuleOrder(Model):
    name = "rule: temporal order"

    def proba(self, x: np.ndarray) -> np.ndarray:
        dwell = FEATURES.index("dwell_before_s")
        opp = FEATURES.index("prev_opposite")
        # After a rest, or after a same-direction movement: a stroke; otherwise a return.
        return ((x[:, dwell] >= 0.6) | (x[:, opp] < 0.5)).astype(float)


class Majority(Model):
    name = "majority class"

    def fit(self, x: np.ndarray, y: np.ndarray) -> Model:
        self.p = float(y.mean() >= 0.5)
        return self

    def proba(self, x: np.ndarray) -> np.ndarray:
        return np.full(len(x), self.p)


class Logistic(Model):
    name = "logistic regression"

    def __init__(self, l2: float = 1.0) -> None:
        self.l2 = l2

    def fit(self, x: np.ndarray, y: np.ndarray) -> Model:
        self.mu = x.mean(axis=0)
        self.sd = x.std(axis=0) + 1e-9
        z = np.hstack([np.ones((len(x), 1)), (x - self.mu) / self.sd])
        w = np.zeros(z.shape[1])
        reg = self.l2 * np.eye(z.shape[1])
        reg[0, 0] = 0.0
        for _ in range(30):  # Newton-Raphson; converges in a few steps
            p = 1 / (1 + np.exp(-(z @ w)))
            grad = z.T @ (p - y) + reg @ w
            hess = (z * (p * (1 - p))[:, None]).T @ z + reg
            step = np.linalg.solve(hess, grad)
            w -= step
            if np.abs(step).max() < 1e-8:
                break
        self.w = w
        return self

    def proba(self, x: np.ndarray) -> np.ndarray:
        z = np.hstack([np.ones((len(x), 1)), (x - self.mu) / self.sd])
        return 1 / (1 + np.exp(-(z @ self.w)))

    def weights(self) -> dict[str, float]:
        return {n: round(float(v), 3) for n, v in zip(("bias", *FEATURES), self.w, strict=True)}

    def save(self, path: Path, manifest: dict) -> None:
        path.write_text(
            json.dumps(
                {
                    "model": "logistic",
                    "features": list(FEATURES),
                    "mu": self.mu.tolist(),
                    "sd": self.sd.tolist(),
                    "w": self.w.tolist(),
                    "manifest": manifest,
                },
                indent=1,
            ),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, path: Path) -> Logistic:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["features"] != list(FEATURES):
            raise ValueError("the model was trained on a different feature set")
        m = cls()
        m.mu, m.sd, m.w = (np.array(data[k]) for k in ("mu", "sd", "w"))
        return m


class _OpenCVTrees(Model):
    def _create(self):  # type: ignore[no-untyped-def]
        raise NotImplementedError

    def fit(self, x: np.ndarray, y: np.ndarray) -> Model:
        import cv2

        self.model = self._create()
        self.model.train(x.astype(np.float32), cv2.ml.ROW_SAMPLE, y.astype(np.int32))
        return self


class Forest(_OpenCVTrees):
    name = "random forest (cv2.ml)"

    def __init__(self, trees: int = 100, depth: int = 6, seed: int = 1) -> None:
        self.trees, self.depth, self.seed = trees, depth, seed

    def _create(self):  # type: ignore[no-untyped-def]
        import cv2

        cv2.setRNGSeed(self.seed)
        m = cv2.ml.RTrees_create()
        m.setMaxDepth(self.depth)
        m.setMinSampleCount(3)
        m.setTermCriteria((cv2.TERM_CRITERIA_MAX_ITER, self.trees, 0))
        return m

    def proba(self, x: np.ndarray) -> np.ndarray:
        import cv2

        # Vote share of the "stroke" class (RTrees returns per-class vote counts).
        votes = self.model.getVotes(x.astype(np.float32), cv2.ml.ROW_SAMPLE)
        classes = list(votes[0])
        counts = votes[1:].astype(float)
        stroke = counts[:, classes.index(1)] if 1 in classes else np.zeros(len(x))
        return stroke / np.maximum(counts.sum(axis=1), 1)


class Boosted(_OpenCVTrees):
    name = "boosted trees (cv2.ml)"

    def __init__(self, rounds: int = 100, depth: int = 2) -> None:
        self.rounds, self.depth = rounds, depth

    def _create(self):  # type: ignore[no-untyped-def]
        import cv2

        m = cv2.ml.Boost_create()
        m.setBoostType(cv2.ml.BOOST_GENTLE)
        m.setWeakCount(self.rounds)
        m.setMaxDepth(self.depth)
        return m

    def proba(self, x: np.ndarray) -> np.ndarray:
        import cv2

        # The summed weak-learner margin (STAT_MODEL_RAW_OUTPUT alone returns the class).
        _, raw = self.model.predict(x.astype(np.float32), flags=cv2.ml.DTREES_PREDICT_SUM)
        return 1 / (1 + np.exp(-np.clip(raw.ravel(), -30, 30)))


@dataclass
class FoldResult:
    group: str
    n: int
    accuracy: float
    stroke_recall: float
    return_recall: float


def arrays(examples: Sequence[Example]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    x = np.array([e.features for e in examples], dtype=float)
    y = np.array([e.label for e in examples], dtype=float)
    g = np.array([e.group for e in examples])
    return x, y, g


def grouped_cv(examples: Sequence[Example], factory: Callable[[], Model]) -> dict:
    """Leave-one-group-out validation: accuracy, balanced accuracy, per-class recall."""
    x, y, g = arrays(examples)
    folds = []
    pred_all = np.zeros(len(y))
    for group in sorted(set(g)):
        test = g == group
        if test.all() or not test.any():
            continue
        train_y = y[~test]
        model = factory()
        if len(set(train_y)) < 2:
            continue
        model.fit(x[~test], train_y)
        pred = (model.proba(x[test]) >= 0.5).astype(float)
        pred_all[test] = pred
        yt = y[test]

        def recall(c: float, yt: np.ndarray = yt, pred: np.ndarray = pred) -> float:
            mask = yt == c
            return float((pred[mask] == c).mean()) if mask.any() else float("nan")

        folds.append(
            FoldResult(
                str(group), int(test.sum()), float((pred == yt).mean()), recall(1), recall(0)
            )
        )
    strokes, returns = y == 1, y == 0
    sr = float((pred_all[strokes] == 1).mean()) if strokes.any() else float("nan")
    rr = float((pred_all[returns] == 0).mean()) if returns.any() else float("nan")
    return {
        "accuracy": round(float((pred_all == y).mean()), 3),
        "balanced_accuracy": round((sr + rr) / 2, 3),
        "stroke_recall": round(sr, 3),
        "return_recall": round(rr, 3),
        "folds": [vars(f) for f in folds],
    }
