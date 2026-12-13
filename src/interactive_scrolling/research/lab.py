"""Research lab core: candidates on identical inputs, movement-level matching (Brief 016A, M158).

* A **candidate** is anything with ``update(tracking) -> list[LabEvent]`` and ``reset()``: the
  production engine (``ProductionCandidate``, any options) or a research recognizer
  (``research.lifecycle``, ``research.circle``, ``research.hand_state``). Every candidate sees
  the same ``TrackingResult`` stream; none sees a future frame (``update`` is strictly causal,
  and the evaluation measures latency from the movement onset to the event).
* **Movement-level matching** (``match_movements``) assigns each directional event to the
  physical movement it belongs to, using ground-truth movement spans (synthetic scenarios, or
  annotated recordings). That separates what segment-level counting mixes up: a correct
  command, a duplicate of it, a *return misread as the opposite command*, a false command
  during a non-command movement, and the phase-lock run.

The rules are versioned (``MATCH_RULES``); a protected evaluation must use a frozen version.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from interactive_scrolling.config.settings import GestureSettings
from interactive_scrolling.gestures.engine import GestureEngine
from interactive_scrolling.gestures.recognizers import RecognizerOptions
from interactive_scrolling.gestures.types import GestureType
from interactive_scrolling.motion.analyzer import MotionAnalyzer
from interactive_scrolling.research.lifecycle import LabEvent
from interactive_scrolling.research.trajectories import (
    OPPOSITE,
    Scenario,
    TruthMove,
    render,
    timeline,
)
from interactive_scrolling.vision.landmarks import TrackingResult

NS = 1_000_000_000

MATCH_RULES = {
    "version": 1,
    # An event belongs to a movement in its direction that began before the event and ended at
    # most ``late_s`` before it (the production decision delay reaches 0.6 s).
    "late_s": 0.7,
}

SWIPE_NAMES = {
    GestureType.INDEX_SWIPE_UP: "up",
    GestureType.INDEX_SWIPE_DOWN: "down",
    GestureType.INDEX_SWIPE_LEFT: "left",
    GestureType.INDEX_SWIPE_RIGHT: "right",
}


class ProductionCandidate:
    """The production motion analysis and gesture engine behind the lab interface."""

    def __init__(
        self,
        settings: GestureSettings | None = None,
        options: RecognizerOptions | None = None,
        name: str = "production",
    ) -> None:
        self.name = name
        self._settings = settings or GestureSettings()
        self._options = options or RecognizerOptions()
        self.reset()

    def reset(self) -> None:
        self._analyzer = MotionAnalyzer()
        self._engine = GestureEngine(self._settings, self._options)

    def update(self, tracking: TrackingResult) -> list[LabEvent]:
        frame = self._engine.update(tracking, self._analyzer.update(tracking))
        out = []
        for e in frame.events:
            name = SWIPE_NAMES.get(e.gesture, e.gesture.value)
            onset = e.timestamp_ns - int((e.duration_s + e.decision_delay_s) * NS)
            out.append(LabEvent(e.timestamp_ns, name, onset, "production"))
        return out


Candidate = Callable[[], object]


def run_frames(candidate, frames: Iterable[tuple[int, tuple, int, int]]) -> list[LabEvent]:  # type: ignore[no-untyped-def]
    """Feed ``(t_ns, hands, width, height)`` frames to a candidate; return its events."""
    events: list[LabEvent] = []
    for i, (t_ns, hands, w, h) in enumerate(frames):
        events.extend(candidate.update(TrackingResult(i, t_ns, w, h, tuple(hands))))
    return events


def run_scenario(scenario: Scenario, candidate) -> list[LabEvent]:  # type: ignore[no-untyped-def]
    from interactive_scrolling.research.synthetic_hand import H, W

    candidate.reset()
    return run_frames(candidate, ((f.t_ns, f.hands, W, H) for f in render(scenario)))


@dataclass
class MovementScore:
    intended: int = 0
    correct: int = 0
    missed: int = 0
    duplicates: int = 0
    return_misread: int = 0
    """Events matched to a natural return: the costly wrong-direction command."""
    false_commands: int = 0
    """Events matched to a partial / drift movement, or to no movement at all."""
    phase_lock_run: int = 0
    """Longest run of consecutive intended strokes that were missed while the return of each
    was taken as the opposite command."""
    latencies_s: list[float] = field(default_factory=list)
    """Movement onset -> event, for correct events."""

    def add(self, other: MovementScore) -> None:
        for name in (
            "intended",
            "correct",
            "missed",
            "duplicates",
            "return_misread",
            "false_commands",
        ):
            setattr(self, name, getattr(self, name) + getattr(other, name))
        self.phase_lock_run = max(self.phase_lock_run, other.phase_lock_run)
        self.latencies_s.extend(other.latencies_s)

    @property
    def wrong(self) -> int:
        return self.return_misread

    def as_dict(self) -> dict:
        lat = sorted(self.latencies_s)

        def pct(q: float) -> float | None:
            return round(lat[min(len(lat) - 1, round(q * (len(lat) - 1)))], 3) if lat else None

        return {
            "intended": self.intended,
            "correct": self.correct,
            "missed": self.missed,
            "duplicates": self.duplicates,
            "return_misread": self.return_misread,
            "false_commands": self.false_commands,
            "phase_lock_run": self.phase_lock_run,
            "latency_p50_s": pct(0.5),
            "latency_p95_s": pct(0.95),
            "latency_p99_s": pct(0.99),
            "latency_n": len(lat),
        }


def match_movements(
    moves: list[TruthMove], events: list[LabEvent], details: list | None = None
) -> MovementScore:
    """Assign directional events to ground-truth movements (``MATCH_RULES``). ``details``, if
    given, receives ``(event, owner movement or None, outcome)`` for every directional event
    (outcome: correct, duplicate, misread_return, false) - for failure visualization."""

    def note(e: LabEvent, owner: TruthMove | None, outcome: str) -> None:
        if details is not None:
            details.append((e, owner, outcome))

    late = int(MATCH_RULES["late_s"] * NS)
    score = MovementScore(intended=sum(1 for m in moves if m.move.command))
    hits: dict[int, int] = {}
    misread: set[int] = set()
    for e in events:
        if e.gesture not in OPPOSITE:
            continue
        owner = None
        for tm in moves:
            if tm.move.direction == e.gesture and tm.t0_ns <= e.t_ns <= tm.t1_ns + late:
                owner = tm  # the latest such movement wins
        if owner is None:
            score.false_commands += 1
            note(e, None, "false")
            continue
        if owner.move.command:
            hits[owner.index] = hits.get(owner.index, 0) + 1
            if hits[owner.index] == 1:
                score.correct += 1
                score.latencies_s.append((e.t_ns - owner.t0_ns) / NS)
                note(e, owner, "correct")
            else:
                score.duplicates += 1
                note(e, owner, "duplicate")
        elif owner.move.kind == "return":
            score.return_misread += 1
            misread.add(owner.index)
            note(e, owner, "misread_return")
        else:
            score.false_commands += 1
            note(e, owner, "false")
    score.missed = score.intended - score.correct
    run = best = 0
    for tm in moves:
        if not tm.move.command:
            continue
        nxt = tm.index + 1
        locked = tm.index not in hits and nxt < len(moves) and nxt in misread
        run = run + 1 if locked else 0
        best = max(best, run)
    score.phase_lock_run = best
    return score


def evaluate_scenarios(
    scenarios: list[Scenario], factories: dict[str, Candidate]
) -> dict[str, dict[str, dict]]:
    """``{candidate: {scenario: score dict + events}}`` on identical rendered frames."""
    out: dict[str, dict[str, dict]] = {}
    for name, factory in factories.items():
        rows: dict[str, dict] = {}
        total = MovementScore()
        for s in scenarios:
            candidate = factory()
            events = run_scenario(s, candidate)
            score = match_movements(timeline(s), events)
            total.add(score)
            rows[s.name] = {
                **score.as_dict(),
                "events": [e.gesture for e in events],
            }
        rows["TOTAL"] = total.as_dict()
        out[name] = rows
    return out
