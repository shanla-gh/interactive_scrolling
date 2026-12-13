"""Brief 016 research sessions as lab input (Brief 016A, M164).

The Director Data Collection Guide produces research-recorder folders (``meta.json``,
``video_NNN.avi``, ``frames.jsonl``, ``events.jsonl``, ``manifest.json``); the research lab
(``scripts/cve_lab.py``, ``research.features``, ``research.circle``) reads landmark frames with a
prompt ``label`` and a prompt ``segment``. This adapter converts one into the other, without
re-running hand tracking (the recorded landmarks are used; re-tracking from the video is
``research.replay``).

Two traps it exists to avoid:

* ``segment`` means the **video file** in ``frames.jsonl`` and the **prompt** in the lab. The
  adapter renames the first to ``video_segment`` and numbers prompts itself.
* Prompt labels are D016 intents (``intended_up``, ``circle_cw``, ``ambiguous``...), not the
  Brief 006-014 labels the gate's expectation table knows. ``TASKS`` maps each to what it may
  be scored for; ``ambiguous`` is excluded from every score (it is ambiguous by design).

Holdout sessions are refused (``research.dataset.holdout_of``): the lab never opens them.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from interactive_scrolling.research.dataset import holdout_of


class ProtectedSessionError(RuntimeError):
    pass


@dataclass(frozen=True)
class Task:
    kind: str
    """``direction``, ``circle``, ``hand_state``, ``pause``, ``negative``, ``gaze`` or
    ``excluded``."""
    value: str | None = None


TASKS: dict[str, Task] = {
    "intended_up": Task("direction", "up"),
    "intended_down": Task("direction", "down"),
    "intended_left": Task("direction", "left"),
    "intended_right": Task("direction", "right"),
    "ambiguous": Task("excluded"),
    "half_heart": Task("negative"),
    "ordinary_activity": Task("negative"),
    "open_palm": Task("pause"),
    "circle_cw": Task("circle", "circle_cw"),
    "circle_ccw": Task("circle", "circle_ccw"),
    "double_fist_left": Task("hand_state", "left"),
    "double_fist_right": Task("hand_state", "right"),
    "gaze_targets": Task("gaze"),
    "gaze_eyes_closed": Task("gaze"),
    "gaze_look_away": Task("gaze"),
    "gaze_off_video": Task("gaze"),
}
SETUP_LABEL = "setup"
"""Frames before the first prompt (the 3 s "Get ready")."""


def task_of(label: str) -> Task:
    """The task of a prompt label; an unknown label is an error, never silently scored."""
    try:
        return TASKS[label]
    except KeyError:
        if label == SETUP_LABEL:
            return Task("excluded")
        raise KeyError(
            f"unknown prompt label {label!r}: add it to research.sessions.TASKS"
        ) from None


def _lines(path: Path) -> list[dict]:
    out = []
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            break  # a torn last line after an interruption: everything before it is valid
    return out


def load_session(directory: Path, *, allow_holdout: bool = False) -> tuple[dict, list[dict]]:
    """``(meta, frames)``: frames in the lab format (``t_ns``, ``w``, ``h``, ``hands``,
    ``repeat``, ``segment`` = prompt number, ``label`` = prompt label, ``video_segment``)."""
    directory = Path(directory)
    if holdout_of(directory) and not allow_holdout:
        raise ProtectedSessionError(f"{directory} is a holdout session; the lab never opens it")
    meta_path = directory / "meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
    prompts = [e for e in _lines(directory / "events.jsonl") if e.get("kind") == "prompt"]
    prompts.sort(key=lambda e: e["t_ns"])
    for p in prompts:
        task_of(p["label"])  # fail early on a label nobody knows how to score
    frames = []
    k = -1
    for record in _lines(directory / "frames.jsonl"):
        if record.get("dropped") or "capture_ns" not in record:
            continue
        t = record["capture_ns"]
        while k + 1 < len(prompts) and prompts[k + 1]["t_ns"] <= t:
            k += 1
        frames.append(
            {
                "t_ns": t,
                "w": record["w"],
                "h": record["h"],
                "hands": record.get("hands") or [],
                "repeat": bool(record.get("repeat", False)),
                "segment": k,
                "label": prompts[k]["label"] if k >= 0 else SETUP_LABEL,
                "video_segment": record.get("segment"),
            }
        )
    return meta, frames


_REPETITIONS = re.compile(r"(\d+) times")


def session_prompts(directory: Path, *, allow_holdout: bool = False) -> list[dict]:
    """The prompts of a session in order: ``segment`` (the lab's prompt number, as in
    ``load_session``), ``label``, ``text`` and ``repetitions`` - the count the prompt asked for
    ("... 4 times"), or None when the text names none (rests, free activity)."""
    directory = Path(directory)
    if holdout_of(directory) and not allow_holdout:
        raise ProtectedSessionError(f"{directory} is a holdout session; the lab never opens it")
    prompts = [e for e in _lines(directory / "events.jsonl") if e.get("kind") == "prompt"]
    prompts.sort(key=lambda e: e["t_ns"])
    out = []
    for k, p in enumerate(prompts):
        match = _REPETITIONS.search(p.get("text", ""))
        out.append(
            {
                "segment": k,
                "label": p["label"],
                "text": p.get("text", ""),
                "repetitions": int(match.group(1)) if match else None,
            }
        )
    return out
