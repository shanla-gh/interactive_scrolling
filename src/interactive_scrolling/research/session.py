"""Research recording of a real, live session (Brief 015, CP 130.1, protocol S01).

The prompted protocols run in Test Mode (``scripts/research_record_015.py``). Natural data needs
the real application: real Shorts, real dispatch, real consequences of a wrong command. This
module records such a session in the same format, plus every dispatched action and its outcome,
and the Director's markers (missed / wrong / unsure).

Rules (Brief 015, research data):
* consent is given **per recording** and never stored as a setting;
* a recording has a hard length limit and stops when the camera stops, when the app closes,
  when free space runs low, or when the writer fails - never unattended for long;
* nothing is uploaded; the recording is registered as development data of the day's group.

``observe`` runs on the processing thread, everything else on the UI thread.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from interactive_scrolling.config.settings import RESEARCH_MAX_MINUTES
from interactive_scrolling.research.dataset import ROLES, Dataset, DatasetError
from interactive_scrolling.research.recorder import RecorderError, ResearchRecorder, preflight

log = logging.getLogger(__name__)

MAX_MINUTES = RESEARCH_MAX_MINUTES
"""Allowed length limits (the settings section owns the list)."""
DEFAULT_MAX_MINUTES = 30
MARKERS = ("missed", "wrong", "unsure")


class LiveResearchSession:
    def __init__(
        self,
        root: Path,
        *,
        clock: Callable[[], float] = time.monotonic,
        recorder_factory: Callable[..., ResearchRecorder] = ResearchRecorder,
    ) -> None:
        self.root = Path(root)
        self._clock = clock
        self._factory = recorder_factory
        self._lock = threading.Lock()
        self._recorder: ResearchRecorder | None = None
        self._deadline = 0.0
        self._started = 0.0
        self.markers = 0
        self.actions = 0
        self.last_result: dict | None = None
        self.last_dir: Path | None = None
        self._role = "development"

    # ------------------------------------------------------------------ state

    @property
    def active(self) -> bool:
        return self._recorder is not None

    @property
    def elapsed_s(self) -> float:
        return self._clock() - self._started if self.active else 0.0

    @property
    def remaining_s(self) -> float:
        return max(0.0, self._deadline - self._clock()) if self.active else 0.0

    def check_space(self, minutes: float, width: int, height: int, fps: float) -> dict:
        return preflight(self.root, minutes, width, height, fps)

    # ------------------------------------------------------------------ control (UI thread)

    def start(
        self,
        *,
        consent: bool,
        max_minutes: int = DEFAULT_MAX_MINUTES,
        camera: dict | None = None,
        conditions: str = "",
        role: str = "development",
        recording_id: str = "",
    ) -> Path:
        if self.active:
            raise RecorderError("A research recording is already running.")
        if role not in ROLES:
            raise RecorderError(f"The dataset role must be one of {ROLES}.")
        recording_id = recording_id.strip()
        if recording_id and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_\-]{1,39}", recording_id):
            raise RecorderError("A recording id may use letters, digits, - and _ (2-40).")
        if role == "holdout" and not recording_id:
            raise RecorderError(
                "An independent evaluation (holdout) needs a fresh id, e.g. H016-05."
            )
        if recording_id and (self.root / recording_id).exists():
            raise RecorderError(f"{recording_id} already exists: use a fresh id.")
        if max_minutes not in MAX_MINUTES:
            raise RecorderError(f"The length limit must be one of {MAX_MINUTES} minutes.")
        cam = dict(camera or {})
        size = cam.get("size") or (1280, 720)
        check = preflight(self.root, max_minutes, size[0], size[1], float(cam.get("fps") or 30))
        if not check["ok"]:
            raise RecorderError(
                f"Not enough free space in {self.root}: {check['free_gb']} GB free, about "
                f"{check['estimated_mb'] / 1024:.1f} GB needed for {max_minutes} minutes plus "
                "a 5 GB margin. Choose another folder or a shorter limit."
            )
        recorder = self._factory(
            self.root,
            "S01: natural session (live application)",
            consent_video=consent,  # raises without consent
            camera=cam,
            recording_id=recording_id or f"S01_live_{datetime.now():%Y%m%d_%H%M%S}",
        )
        path = recorder.start()
        recorder.event(
            "protocol",
            id="S01",
            live=True,
            role=role,
            conditions=conditions,
            max_minutes=max_minutes,
        )
        self._role = role
        self.markers = self.actions = 0
        self._started = self._clock()
        self._deadline = self._started + max_minutes * 60
        with self._lock:
            self._recorder = recorder
        log.info("Live research recording started (limit %d min)", max_minutes)
        return path

    def stop(self, reason: str) -> dict:
        with self._lock:
            recorder, self._recorder = self._recorder, None
        if recorder is None:
            return {}
        recorder.event("note", text=f"stopped: {reason}")
        manifest = recorder.stop()
        self.last_dir = recorder.dir
        try:
            Dataset(self.root).register(
                recorder.id,
                self._role,
                datetime.now().strftime("%Y%m%d"),
                {"protocol": "S01", "live": True, "stop_reason": reason},
            )
        except (DatasetError, OSError) as exc:  # the recording itself is kept and valid
            log.warning("Research recording not registered: %s", exc)
        self.last_result = {"reason": reason, "dir": str(recorder.dir), **manifest}
        log.info("Live research recording stopped (%s)", reason)
        return self.last_result

    def poll(self) -> str | None:
        """Called periodically on the UI thread: a reason when the recording must stop."""
        recorder = self._recorder
        if recorder is None:
            return None
        if recorder.error:
            return recorder.error
        if not recorder.running:
            return "the recorder stopped"
        if self._clock() >= self._deadline:
            return "length limit reached"
        return None

    def mark(self, kind: str) -> bool:
        recorder = self._recorder
        if recorder is None or kind not in MARKERS:
            return False
        recorder.event("marker", label=kind)
        self.markers += 1
        return True

    # ------------------------------------------------------------------ inputs

    def observe(self, frame) -> None:  # type: ignore[no-untyped-def]
        """Every processed frame (processing thread). Never blocks."""
        recorder = self._recorder
        if recorder is not None:
            recorder.submit(frame)

    def on_mode(self, previous, mode, reason: str = "") -> None:  # type: ignore[no-untyped-def]
        """Control mode changes (Live, Test, Disabled, emergency stop), from any thread."""
        recorder = self._recorder
        if recorder is not None:
            recorder.event(
                "mode",
                previous=getattr(previous, "value", str(previous)),
                mode=getattr(mode, "value", str(mode)),
                reason=reason,
            )

    def on_action(self, record) -> None:  # type: ignore[no-untyped-def]
        """Every dispatcher record (accepted, rejected, completed...), from any thread."""
        recorder = self._recorder
        if recorder is None:
            return
        self.actions += 1
        recorder.event("action", **_action_fields(record))


def _action_fields(record) -> dict:  # type: ignore[no-untyped-def]
    """Plain fields of an ``ActionRecord``. The free-text ``detail`` and ``extra`` are left out
    (they can carry page details); ``gesture_ns`` aligns the action with its camera frame."""
    event = record.event
    return {
        "record_id": record.record_id,
        "gesture": getattr(event.gesture, "value", str(event.gesture)),
        "gesture_ns": event.timestamp_ns,
        "action": getattr(record.action, "value", str(record.action)),
        "mode": getattr(record.mode, "value", str(record.mode)),
        "status": getattr(record.status, "value", str(record.status)),
        "reason": record.reason,
        "source": record.source,
        "created_ns": record.created_ns,
        "dispatched_ns": record.dispatched_ns,
        "completed_ns": record.completed_ns,
    }
