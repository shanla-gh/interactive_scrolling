# ruff: noqa: E501 - prompt texts
"""Brief 015 (M130): record a research protocol with raw camera video (Test Mode, no actions).

The real camera, the current hand tracker and gesture engine run as in the app; their per-frame
output and the raw frames go to a research recording (``research_recordings/<id>``, see
``interactive_scrolling/research/recorder.py``). Nothing is sent to a browser. Prompts appear in
the window and are logged as events (prompted intent, to be confirmed by annotation). Keys:

    M  missed command (you made a gesture and it was not recognized)
    W  wrong command (something was recognized that you did not intend)
    U  unsure moment
    Esc  stop early (the recording is kept and closed properly)

Usage (PowerShell, in E:\\interactive_scrolling):
    .venv\\Scripts\\python.exe scripts\\research_record_015.py --protocol P01 --consent
    .venv\\Scripts\\python.exe scripts\\research_record_015.py --protocol N01 --minutes 10 --consent
    .venv\\Scripts\\python.exe scripts\\research_record_015.py --protocol P01 --role holdout --id H016-01 --consent
    .venv\\Scripts\\python.exe scripts\\research_record_015.py --list
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def parse() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--protocol", default="P00")
    p.add_argument("--minutes", type=float, default=5.0, help="length of free protocols (N01, S01)")
    p.add_argument("--camera", type=int, default=0)
    p.add_argument("--backend", default="msmf", choices=["msmf", "dshow"])
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--fps", type=float, default=30.0, help="requested; the real rate is measured")
    p.add_argument(
        "--role", default="development", choices=["development", "validation", "holdout"]
    )
    p.add_argument("--id", default=None, help="recording id (holdouts: e.g. H016-01)")
    p.add_argument(
        "--group", default=None, help="session group for dataset splits (default: today's date)"
    )
    p.add_argument("--conditions", default="", help="free text, e.g. 'laptop camera, daylight'")
    p.add_argument("--out", type=Path, default=ROOT / "research_recordings")
    p.add_argument(
        "--consent", action="store_true", help="you agree to record raw camera video of yourself"
    )
    p.add_argument(
        "--gaze-consent", action="store_true", help="also allowed for gaze research (G protocols)"
    )
    p.add_argument("--list", action="store_true")
    p.add_argument(
        "--synthetic",
        action="store_true",
        help="verification only: a drawn test scene instead of the camera (no person recorded)",
    )
    p.add_argument(
        "--quick",
        action="store_true",
        help="verification only (with --synthetic): every step lasts a tenth of its time",
    )
    return p.parse_args()


def main() -> int:
    args = parse()
    sys.path.insert(0, str(ROOT / "src"))
    from interactive_scrolling.research.protocols import PROTOCOLS

    if args.list:
        for p in PROTOCOLS.values():
            length = f"{p.seconds:.0f} s" if not p.free else "free length (--minutes)"
            print(f"{p.id}  {p.title}  [{length}]  {p.purpose}")
        return 0
    protocol = PROTOCOLS.get(args.protocol)
    if protocol is None:
        print(f"unknown protocol {args.protocol}; --list shows them")
        return 2
    if args.quick:
        from dataclasses import replace

        protocol = replace(
            protocol, steps=tuple(replace(s, seconds=s.seconds / 10) for s in protocol.steps)
        )
    if args.quick and not args.synthetic:
        print("--quick is for verification with --synthetic only")
        return 2
    if args.synthetic:
        args.consent = True  # nothing of a person is recorded
        args.gaze_consent = True
    if not args.consent:
        print(
            "This records raw camera video of you. Add --consent to agree (the files stay on this computer)."
        )
        return 2
    if protocol.gaze and not args.gaze_consent:
        print("Gaze protocols record your face for gaze research. Add --gaze-consent as well.")
        return 2
    if args.role == "holdout" and not args.id:
        print("A holdout needs a fresh id, e.g. --id H016-01")
        return 2

    from datetime import datetime

    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtGui import QColor, QPainter
    from PySide6.QtWidgets import QApplication, QLabel, QVBoxLayout, QWidget

    from interactive_scrolling.config.settings import (
        AppSettings,
        CameraBackend,
        CameraSettings,
        GestureSettings,
    )
    from interactive_scrolling.core.pipeline import VisionPipeline
    from interactive_scrolling.gestures.engine import GestureEngine
    from interactive_scrolling.research.dataset import Dataset
    from interactive_scrolling.research.recorder import ResearchRecorder, preflight
    from interactive_scrolling.ui.video_view import VideoView
    from interactive_scrolling.vision.camera import OpenCVCamera
    from interactive_scrolling.vision.hand_tracker import MediaPipeHandTracker
    from interactive_scrolling.vision.model_assets import default_model_path

    minutes = args.minutes if protocol.free else protocol.seconds / 60 + 0.5
    check = preflight(args.out, minutes, args.width, args.height, args.fps)
    print(f"storage: {check['free_gb']} GB free, about {check['estimated_mb']} MB needed")
    if not check["ok"]:
        print("not enough free space (at least 5 GB must stay free)")
        return 2
    rec_id = args.id or f"{protocol.id}_{datetime.now():%Y%m%d_%H%M%S}"
    camera_info = {
        "index": args.camera,
        "backend": args.backend,
        "requested": [args.width, args.height, args.fps],
    }
    recorder = ResearchRecorder(
        args.out,
        f"{protocol.id}: {protocol.title}",
        consent_video=True,
        consent_gaze=args.gaze_consent,
        camera=camera_info,
        recording_id=rec_id,
    )

    app = QApplication(sys.argv[:1])
    settings = AppSettings()
    window = QWidget()
    window.setWindowTitle(f"Research recording {rec_id}")
    layout = QVBoxLayout(window)
    rec_label = QLabel("● REC   (raw camera video of you is being recorded on this computer)")
    rec_label.setStyleSheet("color: #ff453a; font-weight: 700; padding: 6px;")
    prompt = QLabel("Starting camera...")
    prompt.setStyleSheet("font-size: 20pt; font-weight: 700; padding: 10px;")
    prompt.setWordWrap(True)
    timer_label = QLabel("")
    keys = QLabel("Keys: M missed · W wrong · U unsure · Esc stop")
    view = VideoView(settings.overlay)
    for w in (rec_label, prompt, timer_label, keys):
        layout.addWidget(w)
    layout.addWidget(view, 1)
    window.resize(1100, 820)

    class Dot(QWidget):
        """Full-screen gaze target (G protocols)."""

        def __init__(self) -> None:
            super().__init__(
                None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
            )
            self.pos_frac: tuple[float, float] | None = None
            self.flash = False

        def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
            p = QPainter(self)
            if self.flash:
                # Sync flash: a brightness jump visible on the face in any camera's video and
                # logged on the recording clock, to align a separate (iPhone) recording.
                p.fillRect(self.rect(), QColor("#ffffff"))
                return
            p.fillRect(self.rect(), QColor("#101010"))
            if self.pos_frac:
                x, y = self.pos_frac[0] * self.width(), self.pos_frac[1] * self.height()
                p.setBrush(QColor("#ffd60a"))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(int(x) - 14, int(y) - 14, 28, 28)

    dot = Dot()
    latest: dict = {"frame": None}

    class Listener:
        def on_frame(self, frame) -> None:  # type: ignore[no-untyped-def]
            latest["frame"] = frame
            if state["recording"]:
                recorder.submit(frame)

        def on_camera_state(self, state_, message, session) -> None:  # type: ignore[no-untyped-def]
            print(f"camera: {state_.value} {message}")

        def on_tracker_state(self, state_, message) -> None:  # type: ignore[no-untyped-def]
            print(f"tracker: {state_.value} {message}")

    state = {
        "recording": False,
        "step": -1,
        "step_end": 0.0,
        "started": 0.0,
        "target": -1,
        "done": False,
    }
    engine = GestureEngine(GestureSettings())
    camera_factory = OpenCVCamera
    if args.synthetic:
        sys.path.insert(0, str(ROOT))  # synthetic_scene uses the test helpers
        sys.path.insert(0, str(ROOT / "scripts"))
        from synthetic_scene import SceneCamera

        camera_factory = SceneCamera
        camera_info["synthetic"] = True
    pipeline = VisionPipeline(
        Listener(),
        camera_factory=camera_factory,
        tracker_factory=lambda: MediaPipeHandTracker(settings.tracking, default_model_path()),
        gesture_engine=engine,
    )
    pipeline.set_gestures_enabled(True)  # Test Mode: recognized, logged, never dispatched
    pipeline.launch()
    pipeline.start_camera(
        CameraSettings(
            index=args.camera,
            width=args.width,
            height=args.height,
            fps=args.fps,
            backend=CameraBackend(args.backend),
        )
    )

    def mark(kind: str) -> None:
        recorder.event("marker", label=kind)
        timer_label.setText(f"marked: {kind}")

    def stop(reason: str) -> None:
        if state["done"]:
            return
        state["done"] = True
        state["recording"] = False
        dot.hide()
        manifest = recorder.stop()
        pipeline.shutdown()
        try:
            Dataset(args.out).register(
                rec_id,
                args.role,
                args.group or datetime.now().strftime("%Y%m%d"),
                {"conditions": args.conditions, "protocol": protocol.id, "camera": camera_info},
            )
        except Exception as exc:  # the recording is kept and valid; register it by hand
            print(f"dataset registration failed: {exc}")
        prompt.setText(
            f"Done ({reason}). {manifest.get('frames_written', 0)} frames, {manifest.get('measured_fps')} fps measured. Saved to {recorder.dir}"
        )
        print(
            f"saved {recorder.dir}: {manifest.get('frames_written')} frames written, {manifest.get('frames_dropped')} dropped, {manifest.get('measured_fps')} fps"
            f" (unique {manifest.get('unique_fps')} fps, {manifest.get('repeated_frames')} exact repeats)"
        )
        QTimer.singleShot(3000, app.quit)

    def key_press(event) -> None:  # type: ignore[no-untyped-def]
        k = event.key()
        if k == Qt.Key.Key_M:
            mark("missed")
        elif k == Qt.Key.Key_W:
            mark("wrong")
        elif k == Qt.Key.Key_U:
            mark("unsure")
        elif k == Qt.Key.Key_Escape:
            recorder.event("note", text="stopped early with Esc")
            stop("stopped early")

    window.keyPressEvent = key_press  # type: ignore[method-assign]
    dot.keyPressEvent = key_press  # type: ignore[method-assign]
    window.show()

    def tick() -> None:
        frame = latest["frame"]
        if frame is not None:
            view.set_frame(frame)
        if state["done"]:
            return
        now = time.monotonic()
        if not state["recording"]:
            if frame is None:
                return
            recorder.start()
            state["recording"] = True
            state["started"] = now
            recorder.event(
                "protocol",
                id=protocol.id,
                title=protocol.title,
                role=args.role,
                conditions=args.conditions,
            )
            if protocol.gaze:
                # The gaze calibration in use belongs to the recording (offline gaze replay).
                from interactive_scrolling.gaze.calibration_store import FILE_NAME
                from interactive_scrolling.storage.paths import data_dir

                calibration = data_dir() / FILE_NAME
                if calibration.is_file():
                    shutil.copy2(calibration, recorder.dir / FILE_NAME)
                recorder.event("note", text=f"gaze calibration copied: {calibration.is_file()}")
            state["step_end"] = now + 3.0
            prompt.setText("Get ready...")
            return
        if protocol.gaze and state.get("flash_until"):
            if now < state["flash_until"]:
                return
            state["flash_until"] = 0.0
            dot.flash = False
            dot.update()
            if state.get("finishing"):
                stop("finished")
                return
        if protocol.free:
            remaining = state["started"] + args.minutes * 60 - now
            prompt.setText(f"{protocol.title}: behave naturally. " + " ".join(protocol.notes))
            timer_label.setText(f"{remaining / 60:.1f} min remaining")
            if state["step"] < 0:
                state["step"] = 0
                recorder.event(
                    "prompt",
                    label="ordinary_activity" if protocol.id == "N01" else "natural_session",
                    text=protocol.title,
                )
            if remaining <= 0:
                stop("finished")
            return
        if now < state["step_end"]:
            step = protocol.steps[state["step"]] if state["step"] >= 0 else None
            if step and step.targets:
                per = step.seconds / len(step.targets)
                idx = min(
                    len(step.targets) - 1, int((now - (state["step_end"] - step.seconds)) / per)
                )
                if idx != state["target"]:
                    state["target"] = idx
                    dot.pos_frac = step.targets[idx]
                    geo = dot.geometry()
                    recorder.event(
                        "gaze_target",
                        index=idx,
                        frac=list(step.targets[idx]),
                        screen_px=[
                            geo.x() + step.targets[idx][0] * geo.width(),
                            geo.y() + step.targets[idx][1] * geo.height(),
                        ],
                        screen=[geo.width(), geo.height()],
                        dpr=dot.devicePixelRatioF(),
                    )
                    dot.update()
            timer_label.setText(f"{state['step_end'] - now:.1f} s")
            return
        at_edge = state["step"] in (-1, len(protocol.steps) - 1)
        if protocol.gaze and at_edge and state.get("flashed") != state["step"]:
            # Sync flash at the start and the end (about 0.5 s of white screen).
            state["flashed"] = state["step"]
            state["finishing"] = state["step"] >= 0
            dot.pos_frac = None
            dot.flash = True
            dot.showFullScreen()
            dot.repaint()
            recorder.event("sync_flash", phase="end" if state["finishing"] else "start")
            state["flash_until"] = now + 0.5
            return
        state["step"] += 1
        state["target"] = -1
        if state["step"] >= len(protocol.steps):
            stop("finished")
            return
        step = protocol.steps[state["step"]]
        recorder.event(
            "prompt", label=step.label, text=step.text, seconds=step.seconds, step=state["step"]
        )
        prompt.setText(f"{state['step'] + 1}/{len(protocol.steps)}  {step.text}")
        state["step_end"] = now + step.seconds
        if step.targets:
            dot.showFullScreen()
        else:
            dot.hide()

    timer = QTimer()
    timer.setTimerType(Qt.TimerType.PreciseTimer)
    timer.timeout.connect(tick)
    timer.start(33)
    app.exec()
    if not state["done"]:
        stop("window closed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
