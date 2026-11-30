"""Intended-gesture annotations, stored apart from the raw recording (CP 130.5, 131.1, 131.3).

``annotations.json`` next to a recording; the raw video and sidecar are never modified. Each
annotation is a time span on the recording clock with a label and a confidence class, so
imperfect but intentional gestures, genuine negatives, ambiguous observations and capture
failures stay distinguishable (nothing is silently cleaned away).
"""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

LABELS = (
    "intended_up",
    "intended_down",
    "intended_left",
    "intended_right",
    "natural_return",
    "deliberate_reverse",
    "ordinary_activity",
    "open_palm",
    "half_heart",
    "circle_cw",
    "circle_ccw",
    "double_fist_right",
    "double_fist_left",
    "ambiguous",
    "wrong_prompt",
    "unknown",
)
"""The Brief 015 taxonomy (CP 131.1). Circles and double fists are labelled for Brief 016
research; no recognizer exists for them."""
CLASSES = ("verified", "imperfect", "negative", "ambiguous", "capture_failure")
"""Verified intended gesture / imperfect but intentional / genuine negative / ambiguous
observation / technical capture failure (CP 131.3)."""
FILE = "annotations.json"


class AnnotationError(ValueError):
    pass


@dataclass
class Annotation:
    start_ns: int
    end_ns: int
    label: str
    cls: str = "verified"
    note: str = ""
    source: str = "manual"
    """manual, prompt (from a recording prompt; still to be confirmed), marker (a key pressed
    during the recording)."""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    edited: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))

    def validate(self) -> None:
        if self.label not in LABELS:
            raise AnnotationError(f"unknown label {self.label!r}")
        if self.cls not in CLASSES:
            raise AnnotationError(f"unknown class {self.cls!r}")
        if self.end_ns < self.start_ns:
            raise AnnotationError("an annotation must not end before it starts")


class AnnotationStore:
    def __init__(self, recording_dir: Path) -> None:
        self.path = Path(recording_dir) / FILE
        self.items: list[Annotation] = []
        if self.path.is_file():
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.items = [Annotation(**a) for a in data.get("annotations", [])]

    def add(self, annotation: Annotation) -> Annotation:
        annotation.validate()
        self.items.append(annotation)
        self.items.sort(key=lambda a: a.start_ns)
        return annotation

    def update(self, annotation_id: str, **changes: object) -> Annotation:
        for a in self.items:
            if a.id == annotation_id:
                for k, v in changes.items():
                    setattr(a, k, v)
                a.edited = datetime.now().isoformat(timespec="seconds")
                a.validate()
                return a
        raise AnnotationError(f"no annotation {annotation_id}")

    def remove(self, annotation_id: str) -> None:
        self.items = [a for a in self.items if a.id != annotation_id]

    def save(self) -> Path:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps({"format": 1, "annotations": [asdict(a) for a in self.items]}, indent=1),
            encoding="utf-8",
        )
        tmp.replace(self.path)  # atomic: a crash never leaves half a file
        return self.path

    def at(self, t_ns: int) -> list[Annotation]:
        return [a for a in self.items if a.start_ns <= t_ns <= a.end_ns]
