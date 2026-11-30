# ruff: noqa: E501
"""Brief 015 (M132): failure report for a research recording or a legacy landmark recording.

* A research recording directory (``research_recordings/<id>``): uses its sidecar as recorded
  (the engine output of the live session), or with ``--replay`` replays its video through the
  current tracker and engine (dry run).
* An ordinary video file (.mp4, .mov, .avi, .mkv, .m4v, .webm): replayed through the current
  tracker and engine with its own timestamps (dry run).
* A legacy gesture recording (``recordings/gestures_*.json``, landmarks only): replays the
  landmarks through the current engine (no video, so tracking cannot be re-run).

Writes a JSON report (summary, suspicious moments with clip windows, and - when the recording
has ``annotations.json`` - the score against the annotated intent) and prints a short text
version. Independent holdouts are refused unless ``--final`` is given (see dataset.py).

Usage:
    python scripts/research_analyze_015.py research_recordings\\rec_X [--replay] [--json out.json]
    python scripts/research_analyze_015.py recordings\\gestures_s13_right_....json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VIDEO_SUFFIXES = (".mp4", ".mov", ".avi", ".mkv", ".m4v", ".webm")
sys.path.insert(0, str(ROOT / "scripts"))

from interactive_scrolling.research import analysis  # noqa: E402
from interactive_scrolling.research.annotations import AnnotationStore  # noqa: E402


def legacy_records(path: Path) -> tuple[list[dict], list[tuple[int, int, str]]]:
    """Landmark recording -> engine records (current engine) and its prompted segments."""
    from evaluate_gestures import tracking_of
    from interactive_scrolling.config.settings import GestureSettings
    from interactive_scrolling.gestures.engine import GestureEngine
    from interactive_scrolling.motion.analyzer import MotionAnalyzer
    from interactive_scrolling.research.recorder import _gesture_record

    data = json.loads(path.read_text(encoding="utf-8"))
    engine, analyzer = GestureEngine(GestureSettings()), MotionAnalyzer()
    records, segments = [], []
    current = None
    for i, f in enumerate(data["frames"]):
        tracking = tracking_of(f, False)
        g = engine.update(tracking, analyzer.update(tracking))
        records.append(
            {
                "id": i,
                "capture_ns": f["t_ns"],
                "hands": [
                    {"lm": h["lm"], "handedness": h.get("handedness")} for h in f.get("hands", [])
                ],
                "engine": _gesture_record(g),
            }
        )
        key = (f["segment"], f["label"])
        if key != current:
            segments.append([f["t_ns"], f["t_ns"], f["label"]])
            current = key
        segments[-1][1] = f["t_ns"]
    return records, [tuple(s) for s in segments]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path)
    parser.add_argument("--replay", action="store_true", help="re-run tracking on the video")
    parser.add_argument("--final", action="store_true", help="allow a registered holdout")
    parser.add_argument("--json", type=Path)
    parser.add_argument(
        "--unique-frames",
        action="store_true",
        help="decode the video and count repeated frames (requested vs. really observed fps)",
    )
    args = parser.parse_args()
    from interactive_scrolling.research.dataset import holdout_of

    if holdout_of(args.source) and not args.final:
        print(
            "refused: this looks like an independent holdout; use --final only for the frozen evaluation"
        )
        return 2
    segments: list = []
    annotations: list = []
    if args.source.suffix.lower() in VIDEO_SUFFIXES:
        # An ordinary video file (phone, screen recorder, other camera): its own timestamps are
        # kept (variable frame rate is not resampled), tracking and engine run as a dry run.
        from interactive_scrolling.config.settings import GestureSettings, TrackingSettings
        from interactive_scrolling.gestures.engine import GestureEngine
        from interactive_scrolling.research.replay import iter_video, replay
        from interactive_scrolling.vision.hand_tracker import MediaPipeHandTracker
        from interactive_scrolling.vision.model_assets import default_model_path

        records = replay(
            iter_video(args.source),
            lambda: MediaPipeHandTracker(TrackingSettings(), default_model_path()),
            lambda: GestureEngine(GestureSettings()),
        )
    elif args.source.is_dir():
        from interactive_scrolling.research.replay import RecordingReader, iter_video, replay

        if args.replay:
            from interactive_scrolling.config.settings import GestureSettings, TrackingSettings
            from interactive_scrolling.gestures.engine import GestureEngine
            from interactive_scrolling.vision.hand_tracker import MediaPipeHandTracker
            from interactive_scrolling.vision.model_assets import default_model_path

            records = replay(
                iter_video(args.source),
                lambda: MediaPipeHandTracker(TrackingSettings(), default_model_path()),
                lambda: GestureEngine(GestureSettings()),
            )
        else:
            records = [r for r in RecordingReader(args.source).frames if not r.get("dropped")]
        annotations = AnnotationStore(args.source).items
    else:
        records, segments = legacy_records(args.source)
    found = analysis.suspicious(records)
    report = {
        "source": str(args.source),
        "summary": analysis.summary(records),
        "suspicious_counts": dict(Counter(f["kind"] for f in found)),
        "suspicious": found,
    }
    if segments:
        for f in found:
            f["segment"] = next((s[2] for s in segments if s[0] <= f["t_ns"] <= s[1]), None)
    if annotations:
        report["score"] = analysis.score(records, annotations)
    if args.unique_frames and (
        args.source.is_dir() or args.source.suffix.lower() in VIDEO_SUFFIXES
    ):
        from interactive_scrolling.research.replay import iter_video

        report["unique_frames"] = analysis.unique_frames(
            (f.t_ns, f.image_rgb) for f in iter_video(args.source)
        )
    print(json.dumps({k: v for k, v in report.items() if k != "suspicious"}, indent=1))
    t0 = records[0]["capture_ns"] if records else 0
    for f in found[:40]:
        seg = f" [{f['segment']}]" if f.get("segment") else ""
        print(f"{(f['t_ns'] - t0) / 1e9:8.2f} s  {f['kind']:22s}{seg} {f['detail']}")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
