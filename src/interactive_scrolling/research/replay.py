"""Reading research recordings and replaying video through the current engine (CP 132.1-132.2).

* ``RecordingReader``: a recording's meta, sidecar lines (sorted by frame id), events and
  frames (``frame(i)`` decodes exactly the video frame the sidecar line points to). ``verify``
  checks the manifest checksums, frame counts and the video / sidecar alignment.
* ``iter_video``: frames of a research recording *or an ordinary video file* (for example a
  phone video), with timestamps: the recording's own capture times, or the file's per-frame
  presentation times (``CAP_PROP_POS_MSEC``), so variable-frame-rate files keep their real
  timing (nothing is resampled to 30 fps).
* ``replay``: runs frames through the current tracker, motion analysis and gesture engine -
  **dry run**: no dispatcher, no browser - and returns the same per-frame records the recorder
  writes. Options: a lower frame rate (keep the frames closest to a fixed period), random frame
  loss, a different engine configuration; the tracker is pluggable (future backends).
"""

from __future__ import annotations

import hashlib
import itertools
import json
import random
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


class RecordingError(RuntimeError):
    pass


@dataclass(frozen=True)
class VideoFrame:
    index: int
    t_ns: int
    image_rgb: np.ndarray
    source_record: dict | None = None


class RecordingReader:
    def __init__(self, directory: Path) -> None:
        self.dir = Path(directory)
        if not (self.dir / "meta.json").is_file():
            raise RecordingError(f"{self.dir} is not a research recording (no meta.json)")
        self.meta = json.loads((self.dir / "meta.json").read_text(encoding="utf-8"))
        self.frames = sorted(self._lines("frames.jsonl"), key=lambda r: r["id"])
        self.events = self._lines("events.jsonl")
        manifest = self.dir / "manifest.json"
        self.manifest = (
            json.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else None
        )
        self._caps: dict[int, cv2.VideoCapture] = {}

    def _lines(self, name: str) -> list[dict]:
        path = self.dir / name
        if not path.is_file():
            return []
        out = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                break  # a torn last line after an interruption: everything before it is valid
        return out

    @property
    def written(self) -> list[dict]:
        return [r for r in self.frames if not r.get("dropped") and "segment" in r]

    def frame(self, record: dict) -> np.ndarray:
        """The RGB image of a sidecar record (exact frame, by segment and index)."""
        seg, idx = record["segment"], record["index"]
        cap = self._caps.get(seg)
        if cap is None:
            cap = cv2.VideoCapture(str(self.dir / f"video_{seg:03d}.avi"))
            self._caps[seg] = cap
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, bgr = cap.read()
        if not ok:
            raise RecordingError(f"frame {record['id']} (segment {seg}, index {idx}) unreadable")
        return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)

    def close(self) -> None:
        for cap in self._caps.values():
            cap.release()
        self._caps.clear()

    def verify(self) -> dict:
        """Integrity: checksums, per-segment frame counts vs sidecar, monotonic timestamps."""
        problems: list[str] = []
        if self.manifest is None:
            problems.append("no manifest (the recording did not stop normally)")
        else:
            for name, info in self.manifest.get("files", {}).items():
                path = self.dir / name
                if not path.is_file():
                    problems.append(f"missing {name}")
                    continue
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if digest != info["sha256"]:
                    problems.append(f"checksum mismatch: {name}")
        per_segment: dict[int, int] = {}
        for r in self.written:
            per_segment[r["segment"]] = per_segment.get(r["segment"], 0) + 1
        for seg, n in per_segment.items():
            cap = cv2.VideoCapture(str(self.dir / f"video_{seg:03d}.avi"))
            count = 0
            while cap.grab():
                count += 1
            cap.release()
            if count != n:
                problems.append(f"segment {seg}: {count} video frames, {n} sidecar lines")
        ts = [r["capture_ns"] for r in self.frames]
        if any(b <= a for a, b in itertools.pairwise(ts)):
            problems.append("capture timestamps not strictly increasing")
        ids = [r["id"] for r in self.frames]
        if ids != list(range(len(ids))):
            problems.append("frame ids are not contiguous (lost sidecar lines)")
        intervals = np.diff(ts) / 1e6 if len(ts) > 1 else np.array([])
        return {
            "ok": not problems,
            "problems": problems,
            "frames": len(self.frames),
            "written": len(self.written),
            "dropped": len(self.frames) - len(self.written),
            "segments": len(per_segment),
            "interval_ms": None
            if not len(intervals)
            else {
                "median": round(float(np.median(intervals)), 2),
                "p95": round(float(np.percentile(intervals, 95)), 2),
                "max": round(float(intervals.max()), 2),
            },
        }


def iter_video(source: Path) -> Iterator[VideoFrame]:
    """Frames with their real timestamps: a research recording's capture times, or a video
    file's presentation times (variable frame rate kept)."""
    source = Path(source)
    if source.is_dir():
        reader = RecordingReader(source)
        try:
            for i, record in enumerate(reader.written):
                yield VideoFrame(i, record["capture_ns"], reader.frame(record), record)
        finally:
            reader.close()
        return
    cap = cv2.VideoCapture(str(source))
    if not cap.isOpened():
        raise RecordingError(f"cannot open video {source}")
    i = 0
    last_ns = -1
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    try:
        while True:
            ok, bgr = cap.read()
            if not ok:
                break
            ms = cap.get(cv2.CAP_PROP_POS_MSEC)
            t_ns = int(ms * 1e6) if ms and ms > 0 else int(i * 1e9 / fps)
            if t_ns <= last_ns:  # some containers repeat a time stamp: keep order strictly
                t_ns = last_ns + 1
            last_ns = t_ns
            yield VideoFrame(i, t_ns, cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
            i += 1
    finally:
        cap.release()


def thin(
    frames: Iterator[VideoFrame], fps: float | None = None, drop: float = 0.0, seed: int = 1
) -> Iterator[VideoFrame]:
    """Lower-frame-rate replay (keep the frame closest to each 1/fps tick) and random loss."""
    rng = random.Random(seed)
    next_tick = None
    for f in frames:
        if fps:
            period = int(1e9 / fps)
            if next_tick is None:
                next_tick = f.t_ns
            if f.t_ns + period // 2 < next_tick:
                continue
            next_tick += period
        if drop and rng.random() < drop:
            continue
        yield f


TrackerFactory = Callable[[], object]


def process_frames(
    frames: Iterator[VideoFrame],
    tracker_factory: TrackerFactory,
    engine_factory: Callable[[], object] | None = None,
    inference_max_width: int | None = None,
) -> Iterator[tuple[VideoFrame, object, object]]:
    """Yield ``(frame, tracking, gesture_frame)`` through the same stages as
    ``core.pipeline``: optional inference downscale, tracker, motion analysis, gesture engine.
    A dry run: nothing is dispatched. ``gesture_frame`` is None without an engine factory."""
    from interactive_scrolling.motion.analyzer import MotionAnalyzer
    from interactive_scrolling.vision.landmarks import TrackingResult

    tracker = tracker_factory()
    engine = engine_factory() if engine_factory else None
    analyzer = MotionAnalyzer()
    try:
        for f in frames:
            image = f.image_rgb
            height, width = image.shape[:2]
            if inference_max_width and width > inference_max_width:
                size = (inference_max_width, max(1, round(height * inference_max_width / width)))
                small = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
            else:
                small = image
            hands = tracker.process(small, f.t_ns // 1_000_000)  # type: ignore[attr-defined]
            tracking = TrackingResult(
                frame_index=f.index,
                timestamp_ns=f.t_ns,
                image_width=width,
                image_height=height,
                hands=tuple(hands),
            )
            motion = analyzer.update(tracking)
            g = engine.update(tracking, motion) if engine is not None else None  # type: ignore[attr-defined]
            yield f, tracking, g
    finally:
        close = getattr(tracker, "close", None)
        if close:
            close()


def replay(
    frames: Iterator[VideoFrame],
    tracker_factory: TrackerFactory,
    engine_factory: Callable[[], object] | None = None,
    limit: int | None = None,
    inference_max_width: int | None = None,
) -> list[dict]:
    """Dry-run replay; returns records in the recorder's format (``engine`` filled when an
    engine factory is given)."""
    from interactive_scrolling.research.recorder import _gesture_record, _hand_record

    out = []
    stream = process_frames(frames, tracker_factory, engine_factory, inference_max_width)
    try:
        for n, (f, tracking, g) in enumerate(stream):
            out.append(
                {
                    "id": n,
                    "source_index": f.index,
                    "capture_ns": f.t_ns,
                    "w": tracking.image_width,
                    "h": tracking.image_height,
                    "hands": [_hand_record(h) for h in tracking.hands],
                    "engine": _gesture_record(g),
                }
            )
            if limit is not None and n + 1 >= limit:
                break
    finally:
        stream.close()
    return out
