# ruff: noqa: E501 - usage text
"""Brief 015 (M129/M131): import a video file (iPhone, other camera) as a research recording.

The file is decoded with its own timestamps (variable frame rate kept, never converted to
30 fps), run through the current hand tracker and gesture engine as a dry run, and written in
the research format (MJPG segments + frames.jsonl + manifest), so the annotation tool, the
analysis and the dataset manifest treat it like a recording made by the app. The source file is
not modified or deleted; its name, size and SHA-256 are kept in meta.json.

Usage (PowerShell, in E:\\interactive_scrolling):
    .venv\\Scripts\\python.exe scripts\\research_import_015.py C:\\Users\\me\\Pictures\\IMG_0412.MOV --id I01_iphone_P01 --protocol P01 --consent
    .venv\\Scripts\\python.exe scripts\\research_import_015.py clip.mp4 --id H016-04 --role holdout --group 20261205 --protocol P01 --consent
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class _Imported:
    """The fields of a ProcessedFrame the recorder reads."""

    image_rgb: object
    capture_ns: int
    tracking: object
    gestures: object
    sample_ns: int | None = None
    completed_ns: int = 0
    inference_ms: float | None = None


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("video", type=Path)
    p.add_argument("--id", required=True, help="new recording id, e.g. I01_iphone_P01")
    p.add_argument("--protocol", default="", help="the protocol performed (P01, N01, ...)")
    p.add_argument(
        "--role", default="development", choices=["development", "validation", "holdout"]
    )
    p.add_argument("--group", default=None, help="session group (default: today's date)")
    p.add_argument("--conditions", default="")
    p.add_argument(
        "--camera", default="iPhone (offline file)", help="free text, e.g. 'iPhone 13, 1080p60'"
    )
    p.add_argument("--out", type=Path, default=ROOT / "research_recordings")
    p.add_argument(
        "--mirrored",
        action="store_true",
        help="the video is a mirror image (iPhone front camera with 'Mirror Front Camera' on): "
        "flip it back so left and right match the app's unmirrored camera frames",
    )
    p.add_argument(
        "--consent",
        action="store_true",
        help="the video shows you; you agree to keep it for research",
    )
    args = p.parse_args()
    if not args.consent:
        print(
            "This keeps a copy of a video of you for research. Add --consent to agree (it stays on this computer)."
        )
        return 2
    if not args.video.is_file():
        print(f"no such file: {args.video}")
        return 2

    from datetime import datetime

    import cv2

    from interactive_scrolling.config.settings import GestureSettings, TrackingSettings
    from interactive_scrolling.gestures.engine import GestureEngine
    from interactive_scrolling.research.dataset import Dataset
    from interactive_scrolling.research.recorder import ResearchRecorder, preflight
    from interactive_scrolling.research.replay import iter_video, process_frames
    from interactive_scrolling.vision.hand_tracker import MediaPipeHandTracker
    from interactive_scrolling.vision.model_assets import default_model_path

    cap = cv2.VideoCapture(str(args.video))
    width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    nominal = cap.get(cv2.CAP_PROP_FPS) or 30.0
    cap.release()
    minutes = frames / nominal / 60 if frames > 0 else 10
    check = preflight(args.out, minutes, width or 1280, height or 720, nominal)
    print(
        f"{args.video.name}: {width}x{height}, {frames} frames, nominal {nominal:.2f} fps; about {check['estimated_mb']:.0f} MB needed, {check['free_gb']} GB free"
    )
    if not check["ok"]:
        print("not enough free space (at least 5 GB must stay free)")
        return 2
    digest = hashlib.sha256()
    with args.video.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    camera = {
        "source_file": args.video.name,
        "source_bytes": args.video.stat().st_size,
        "source_sha256": digest.hexdigest(),
        "description": args.camera,
        "size": [width, height],
        "fps": nominal,
        "note": "imported offline; capture_ns are the file's presentation times from 0",
        "flipped_on_import": bool(args.mirrored),
        "orientation": "rotation metadata applied by the decoder (as the phone displays it)",
    }
    # A damaged file must fail before anything is created (no half-made recording).
    from interactive_scrolling.research.replay import RecordingError

    try:
        next(iter(iter_video(args.video)))
    except (RecordingError, StopIteration) as exc:
        print(f"{args.video.name} cannot be read as a video: {exc or 'no frames'}")
        return 2
    recorder = ResearchRecorder(
        args.out,
        f"{args.protocol or 'video'}: imported video file",
        consent_video=True,
        camera=camera,
        recording_id=args.id,
    )
    recorder.start()
    recorder.event(
        "protocol", id=args.protocol, imported=True, role=args.role, conditions=args.conditions
    )

    def frames():  # type: ignore[no-untyped-def]
        for f in iter_video(args.video):
            if args.mirrored:
                f = type(f)(f.index, f.t_ns, cv2.flip(f.image_rgb, 1), f.source_record)
            yield f

    stream = process_frames(
        frames(),
        lambda: MediaPipeHandTracker(TrackingSettings(), default_model_path()),
        lambda: GestureEngine(GestureSettings()),
    )
    n = 0
    try:
        for f, tracking, g in stream:
            recorder.submit(_Imported(f.image_rgb, f.t_ns, tracking, g), block=True)
            n += 1
            if n % 300 == 0:
                print(f"  {n} frames")
    finally:
        stream.close()
        manifest = recorder.stop()
    Dataset(args.out).register(
        args.id,
        args.role,
        args.group or datetime.now().strftime("%Y%m%d"),
        {
            "conditions": args.conditions,
            "protocol": args.protocol,
            "camera": args.camera,
            "imported": True,
        },
    )
    print(
        f"saved {recorder.dir}: {manifest.get('frames_written')} frames, {manifest.get('measured_fps')} fps measured from the file's timestamps, registered as {args.role}"
    )
    return 0 if not manifest.get("error") else 1


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "src"))
    raise SystemExit(main())
