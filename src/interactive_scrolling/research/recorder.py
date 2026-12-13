"""Raw camera recording with a time-aligned observation sidecar (Brief 015, CP 130.1-130.6).

Layout of one recording (``research_recordings/<id>/``)::

    meta.json         camera, codec, consent, app version, purpose, created
    video_000.avi ... MJPG segments (one every ``SEGMENT_S`` seconds of frames)
    frames.jsonl      one line per camera frame: id, timestamps, video position, landmarks,
                      the engine's candidates / rejection / events (or "dropped": true)
    events.jsonl      prompts, manual markers, dispatched actions and results, notes
    manifest.json     written at stop: counts, duration, measured fps, sizes, SHA-256 per file

Design:
* **Never blocks the camera or UI thread.** ``submit`` puts the frame in a bounded queue; a
  writer thread encodes and writes. When the queue is full the frame is not written and its
  sidecar line says ``"dropped": true`` - the alignment between video and sidecar stays exact
  (every written frame has its ``segment`` and ``index``).
* **Intra-frame video** (MJPG, quality ``JPEG_QUALITY``): every frame decodes on its own,
  segments limit what a crash can lose, and the JSON lines are flushed every second.
* **One clock:** all timestamps are ``time.perf_counter_ns`` of this process (the pipeline's
  clock); the camera driver's sample time is kept where Media Foundation reports it.
* **Consent:** the camera frames show the person (face included). Nothing starts without an
  explicit ``consent_video=True``; eye-region / gaze observations need ``consent_gaze``.
* **Storage:** ``preflight`` refuses to start below ``MIN_FREE_GB`` free space and estimates
  the size; the recorder stops itself if free space falls below that during recording.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import queue
import shutil
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np

log = logging.getLogger(__name__)

SEGMENT_S = 60.0
JPEG_QUALITY = 95
QUEUE_FRAMES = 90
"""About 3 s at 30 fps: absorbs disk hiccups; beyond that frames are dropped and counted."""
MIN_FREE_GB = 5.0
MB_PER_MINUTE_720P = 300.0  # measured: 286 MB/min for real 720p30 webcam frames (b15)
"""Measured: MJPG quality 95 of 1280 x 720 camera content, about 64 KB per frame at 30 fps."""
FORMAT_VERSION = 1


class RecorderError(RuntimeError):
    pass


def default_root() -> Path:
    from interactive_scrolling.storage.paths import data_dir

    return data_dir() / "research_recordings"


def estimate_mb(minutes: float, width: int = 1280, height: int = 720, fps: float = 30.0) -> float:
    return MB_PER_MINUTE_720P * minutes * (width * height) / (1280 * 720) * fps / 30.0


def preflight(
    root: Path, minutes: float, width: int = 1280, height: int = 720, fps: float = 30.0
) -> dict:
    """Free space and estimated size before a recording (refuses below ``MIN_FREE_GB``)."""
    root.mkdir(parents=True, exist_ok=True)
    free_gb = shutil.disk_usage(root).free / 2**30
    need_mb = estimate_mb(minutes, width, height, fps)
    return {
        "root": str(root),
        "free_gb": round(free_gb, 1),
        "estimated_mb": round(need_mb),
        "ok": free_gb - need_mb / 1024 >= MIN_FREE_GB,
    }


def _hand_record(h) -> dict:  # type: ignore[no-untyped-def]
    return {
        "lm": [[round(float(v), 5) for v in row] for row in h.landmarks],
        "world": None
        if getattr(h, "world_landmarks", None) is None
        else [[round(float(v), 5) for v in row] for row in h.world_landmarks],
        "handedness": h.handedness.value,
        "score": None if h.handedness_score is None else round(float(h.handedness_score), 3),
    }


def _gesture_record(g) -> dict | None:  # type: ignore[no-untyped-def]
    """The current engine's per-frame output (observation only)."""
    if g is None:
        return None
    rej = g.rejection
    return {
        "status": getattr(g.status, "value", str(g.status)),
        "detail": g.status_detail,
        "track": g.control_track_id,
        "handedness": getattr(g.control_handedness, "value", None),
        "pose": g.pose,
        "phase": getattr(g.phase, "value", str(g.phase)) if g.phase is not None else None,
        "candidates": [[c.gesture.value, round(float(c.progress), 3)] for c in g.candidates],
        "rejection": None
        if rej is None
        else {
            "gesture": rej.gesture.value,
            "code": str(rej.code),
            "reason": rej.reason,
            "measured": rej.measured,
            "required": rej.required,
        },
        "events": [
            {
                "gesture": e.gesture.value,
                "t_ns": e.timestamp_ns,
                "duration_s": e.duration_s,
                "decision_s": e.decision_delay_s,
                "detector": e.detector,
            }
            for e in g.events
        ],
    }


def frame_record(frame, frame_id: int) -> dict:  # type: ignore[no-untyped-def]
    t = frame.tracking
    return {
        "id": frame_id,
        "capture_ns": frame.capture_ns,
        "sample_ns": frame.sample_ns,
        "repeat": bool(getattr(frame, "repeat", False)),
        "completed_ns": frame.completed_ns,
        "inference_ms": None if frame.inference_ms is None else round(frame.inference_ms, 2),
        "w": t.image_width,
        "h": t.image_height,
        "hands": [_hand_record(h) for h in t.hands],
        "engine": _gesture_record(frame.gestures),
    }


@dataclass
class _Stats:
    written: int = 0
    repeats: int = 0  # frames bit-identical to the previous one (Brief 016A)
    dropped: int = 0
    bytes_video: int = 0
    first_ns: int | None = None
    last_ns: int | None = None
    events: int = 0
    segments: list[str] = field(default_factory=list)


class ResearchRecorder:
    def __init__(
        self,
        root: Path,
        purpose: str,
        *,
        consent_video: bool,
        consent_gaze: bool = False,
        camera: dict | None = None,
        recording_id: str | None = None,
        clock=time.perf_counter_ns,  # type: ignore[no-untyped-def]
    ) -> None:
        if not consent_video:
            raise RecorderError(
                "Raw camera recording needs your explicit consent: the video shows you."
            )
        self.root = root
        self.purpose = purpose
        self.consent_gaze = consent_gaze
        self.camera = camera or {}
        self._clock = clock
        self.id = recording_id or f"rec_{datetime.now():%Y%m%d_%H%M%S}"
        self.dir = root / self.id
        self._queue: queue.Queue = queue.Queue(maxsize=QUEUE_FRAMES)
        self._events: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._next_id = 0
        self.stats = _Stats()
        self.error: str | None = None
        self.running = False
        self._manifest: dict | None = None

    # ------------------------------------------------------------------ control

    def start(self) -> Path:
        if self.dir.exists():
            raise RecorderError(f"{self.dir} already exists (recordings are never overwritten)")
        check = preflight(self.root, minutes=10)
        if not check["ok"]:
            raise RecorderError(
                f"Not enough free space for a research recording ({check['free_gb']} GB free, "
                f"at least {MIN_FREE_GB} GB required)."
            )
        self.dir.mkdir(parents=True)
        from interactive_scrolling import __version__

        meta = {
            "format": FORMAT_VERSION,
            "id": self.id,
            "purpose": self.purpose,
            "app_version": __version__,
            "created": datetime.now().isoformat(timespec="seconds"),
            "clock": "time.perf_counter_ns of the recording process",
            "camera": self.camera,
            "video": {
                "codec": "MJPG",
                "container": "avi",
                "quality": JPEG_QUALITY,
                "segment_s": SEGMENT_S,
                "color": "BGR as stored by OpenCV (frames arrive RGB and are converted)",
            },
            "consent": {"video": True, "gaze": self.consent_gaze},
        }
        (self.dir / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
        self.running = True
        self._thread = threading.Thread(target=self._writer, name="research-recorder", daemon=True)
        self._thread.start()
        log.info("Research recording started: %s", self.dir)
        return self.dir

    def stop(self) -> dict:
        """Finish the recording and write its manifest. Also needed after the writer stopped
        by itself (low disk space, write error): the manifest is written exactly once."""
        if self._thread is None:
            return {}
        if self._manifest is not None:
            return self._manifest
        self.running = False
        self._stop.set()
        self._thread.join(timeout=30)
        self._manifest = self._write_manifest()
        return self._manifest

    # ------------------------------------------------------------------ input (any thread)

    def submit(self, frame, block: bool = False) -> bool:  # type: ignore[no-untyped-def]
        """Queue one ``ProcessedFrame``. Never blocks unless ``block`` (offline import, where
        no camera is waiting); returns False when the frame had to be dropped."""
        if not self.running:
            return False
        frame_id = self._next_id
        self._next_id += 1
        record = frame_record(frame, frame_id)
        try:
            if not block:
                self._queue.put_nowait((frame.image_rgb, record))
                return True
            while True:  # wait for the writer, but never for a writer that has stopped
                try:
                    self._queue.put((frame.image_rgb, record), timeout=0.5)
                    return True
                except queue.Full:
                    if not self.running:
                        raise
        except queue.Full:
            record["dropped"] = True
            self._events.put(("frame", record))
            return False

    def event(self, kind: str, **payload: Any) -> None:
        """A prompt, marker, dispatched action, result or note, on the recording clock."""
        if not self.running:
            return
        self._events.put(("event", {"t_ns": self._clock(), "kind": kind, **payload}))

    # ------------------------------------------------------------------ writer thread

    def _writer(self) -> None:
        frames_f = (self.dir / "frames.jsonl").open("a", encoding="utf-8")
        events_f = (self.dir / "events.jsonl").open("a", encoding="utf-8")
        writer = None
        segment_start_ns = None
        segment_index = 0
        index_in_segment = 0
        last_flush = time.monotonic()
        try:
            while not (self._stop.is_set() and self._queue.empty()):
                self._drain_events(frames_f, events_f)
                try:
                    image, record = self._queue.get(timeout=0.1)
                except queue.Empty:
                    continue
                h, w = image.shape[:2]
                t = record["capture_ns"]
                if writer is None or (t - segment_start_ns) / 1e9 >= SEGMENT_S:
                    if writer is not None:
                        writer.release()
                        segment_index += 1
                    name = f"video_{segment_index:03d}.avi"
                    fps = float(self.camera.get("fps") or 30.0)
                    writer = cv2.VideoWriter(
                        str(self.dir / name), cv2.VideoWriter_fourcc(*"MJPG"), fps, (w, h)
                    )
                    writer.set(cv2.VIDEOWRITER_PROP_QUALITY, JPEG_QUALITY)
                    if not writer.isOpened():
                        raise RecorderError(f"could not open {name} for writing")
                    self.stats.segments.append(name)
                    segment_start_ns, index_in_segment = t, 0
                writer.write(cv2.cvtColor(np.ascontiguousarray(image), cv2.COLOR_RGB2BGR))
                record["segment"] = segment_index
                record["index"] = index_in_segment
                index_in_segment += 1
                frames_f.write(json.dumps(record) + "\n")
                self.stats.written += 1
                self.stats.repeats += bool(record.get("repeat"))
                self.stats.first_ns = self.stats.first_ns or t
                self.stats.last_ns = t
                if time.monotonic() - last_flush >= 1.0:
                    frames_f.flush()
                    events_f.flush()
                    last_flush = time.monotonic()
                    if shutil.disk_usage(self.dir).free / 2**30 < MIN_FREE_GB:
                        self.error = "stopped: free disk space fell below the safety margin"
                        log.warning("Research recording %s", self.error)
                        self.running = False
                        self._stop.set()
            self._drain_events(frames_f, events_f)
        except Exception as exc:  # never take the app down
            self.error = f"{type(exc).__name__}: {exc}"
            log.exception("Research recording failed")
            self.running = False
        finally:
            if writer is not None:
                writer.release()
            frames_f.close()
            events_f.close()

    def _drain_events(self, frames_f, events_f) -> None:  # type: ignore[no-untyped-def]
        while True:
            try:
                kind, record = self._events.get_nowait()
            except queue.Empty:
                return
            if kind == "frame":
                frames_f.write(json.dumps(record) + "\n")
                self.stats.dropped += 1
            else:
                events_f.write(json.dumps(record) + "\n")
                self.stats.events += 1

    def _write_manifest(self) -> dict:
        files = {}
        for path in sorted(self.dir.iterdir()):
            if path.name == "manifest.json":
                continue
            digest = hashlib.sha256()
            with path.open("rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    digest.update(chunk)
            files[path.name] = {"bytes": path.stat().st_size, "sha256": digest.hexdigest()}
        s = self.stats
        duration = (s.last_ns - s.first_ns) / 1e9 if s.first_ns and s.last_ns else 0.0
        manifest = {
            "id": self.id,
            "frames_written": s.written,
            "frames_dropped": s.dropped,
            "events": s.events,
            "duration_s": round(duration, 2),
            "measured_fps": round((s.written - 1) / duration, 2) if duration > 0 else None,
            # Brief 016A: new images per second. A camera that pads its rate repeats frames;
            # the delivered rate above then overstates what the engine really observes.
            "repeated_frames": s.repeats,
            "unique_fps": (
                round((s.written - s.repeats - 1) / duration, 2) if duration > 0 else None
            ),
            "segments": s.segments,
            "error": self.error,
            "files": files,
        }
        with contextlib.suppress(OSError):
            (self.dir / "manifest.json").write_text(
                json.dumps(manifest, indent=1), encoding="utf-8"
            )
        return manifest
