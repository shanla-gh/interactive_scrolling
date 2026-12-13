# ruff: noqa: E501 - report lines
"""Brief 015.2 (M151): the real window under combined load, with the physical webcam.

The application window runs with the real camera and the real hand landmarker, exactly as the
app builds them. Four phases of ``--seconds`` each:

* A: baseline;
* B: Diagnostics open;
* C: B plus a custom effect (animated GIF + WAV, generated in a temporary folder) triggered
  twice a second through the action-outcome bus;
* D: C plus voice. ``voice_probe_015.py`` runs two WebView2 voice peers with Chromium's
  generated audio (no real microphone).

Measured per phase:

* frames processed per second;
* capture-to-result latency (median / p95);
* dropped frames;
* UI stalls;
* process CPU.

No image is stored. The camera sees whoever sits in front of it; frames stay in memory.
Not a physical validation of voice or effects quality: it measures their cost.

    .venv\\Scripts\\python.exe scripts\\benchmark_combined_0152.py --seconds 20 --json reports\\b152\\combined.json
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--seconds", type=float, default=20.0)
    ap.add_argument("--json", type=Path)
    ap.add_argument(
        "--replay",
        action="store_true",
        help="Brief 016A: a replay camera (public sample photograph moved at 30 fps) instead "
        "of the physical webcam; Diagnostics on the Tracking tab (camera details with the CVE status) and RGB hand "
        "feedback acknowledgements in phases C and D",
    )
    args = ap.parse_args()
    sys.path.insert(0, str(ROOT))
    import psutil
    from PIL import Image
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication

    from interactive_scrolling.actions.registry import ActionOutcome
    from interactive_scrolling.actions.types import ActionStatus, ActionType
    from interactive_scrolling.config.settings import AppSettings
    from interactive_scrolling.effects.custom import CustomEffect, EffectStore
    from interactive_scrolling.services import offline_services
    from interactive_scrolling.ui.effect_player import EffectPlayer
    from interactive_scrolling.ui.main_window import MainWindow
    from interactive_scrolling.vision.camera import OpenCVCamera
    from interactive_scrolling.vision.hand_tracker import MediaPipeHandTracker
    from interactive_scrolling.vision.landmarks import Handedness
    from interactive_scrolling.vision.model_assets import default_model_path

    app = QApplication(sys.argv[:1])

    def wait(ms: int) -> None:
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    settings = AppSettings()
    camera_factory = OpenCVCamera
    if args.replay:
        sys.path.insert(0, str(ROOT / "scripts"))
        import cv2

        from interactive_scrolling.vision.camera import Frame
        from tracker_lab_016 import Condition, base_frame, sequence

        clip = [
            cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
            for _, img, _ in sequence(Condition("bench", 140.0, 1.0, False, 2.0), base_frame())
        ]

        class ReplayCamera:
            def __init__(self, camera_settings) -> None:  # type: ignore[no-untyped-def]
                self.actual_width, self.actual_height = 1280, 720
                self.n, self.next_t = 0, 0.0

            def open(self) -> None:
                self.next_t = time.perf_counter()

            def read(self):  # type: ignore[no-untyped-def]
                self.next_t += 1 / 30
                delay = self.next_t - time.perf_counter()
                if delay > 0:
                    time.sleep(delay)
                self.n += 1
                image = clip[self.n % len(clip)].copy()
                return Frame(image_bgr=image, index=self.n - 1, timestamp_ns=time.perf_counter_ns())

            def close(self) -> None:
                pass

        camera_factory = ReplayCamera
    window = MainWindow(
        settings,
        camera_factory=camera_factory,
        tracker_factory=lambda: MediaPipeHandTracker(settings.tracking, default_model_path()),
        services=offline_services(),
    )
    window.resize(1536, 824)
    window.show()
    window.start_camera()
    wait(4000)  # camera warm-up and first inference

    tmp = Path(tempfile.mkdtemp(prefix="is_bench_"))
    frames = [Image.new("RGB", (240, 240), (40 * i % 255, 120, 200)) for i in range(12)]
    gif = tmp / "fx.gif"
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=60, loop=0)
    wav_path = tmp / "fx.wav"
    with wave.open(str(wav_path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(22050)
        w.writeframes(b"\x00\x10" * (22050 // 2))
    store = EffectStore.load(tmp / "effects")
    effect = store.add(
        CustomEffect(
            id="bench",
            name="bench",
            trigger="next_short",
            image=store.import_file(gif, "image"),
            sound=store.import_file(wav_path, "sound"),
            enabled=True,
            duration_ms=400,
            cooldown_s=0.5,
        )
    )
    player = EffectPlayer(store, window.preview)
    proc = psutil.Process()
    results: dict[str, dict] = {}
    voice = None

    def phase(name: str, effects: bool) -> None:
        window.pipeline.metrics()  # settle
        stalls0 = window.stall_monitor.stall_count
        proc.cpu_percent(None)
        fps, lat = [], []
        dropped0 = window.pipeline.metrics().frames_dropped
        end = time.monotonic() + args.seconds
        next_fx = time.monotonic()
        while time.monotonic() < end:
            if effects and args.replay and time.monotonic() >= next_fx:
                window.hand_feedback.acknowledge(Handedness.RIGHT)  # RGB hand feedback
            if effects and time.monotonic() >= next_fx:
                player.on_outcome(
                    ActionOutcome(
                        ActionType.NEXT_SHORT,
                        ActionStatus.SUCCEEDED,
                        "button",
                        request_id=uuid.uuid4().hex,
                    )
                )
                next_fx += 0.5
            wait(100)
            m = window.pipeline.metrics()
            fps.append(m.processing_fps)
            if m.latency_ms is not None:
                lat.append(m.latency_ms)
        m = window.pipeline.metrics()
        results[name] = {
            "processed_fps_median": round(statistics.median(fps), 1),
            "latency_ms_median": round(statistics.median(lat), 2) if lat else None,
            "latency_ms_p95": round(sorted(lat)[int(0.95 * (len(lat) - 1))], 2) if lat else None,
            "dropped": m.frames_dropped - dropped0,
            "ui_stalls": window.stall_monitor.stall_count - stalls0,
            "ui_stall_max_ms_so_far": round(window.stall_monitor.max_stall_ms, 1),
            "cpu_percent_app_process": round(proc.cpu_percent(None) / psutil.cpu_count(), 1),
            "effects_played": len(player.played),
        }
        print(name, results[name], flush=True)

    try:
        phase("A_baseline", False)
        window.console.set_expanded(True)
        if args.replay:
            tabs = window.console.tabs
            tabs.setCurrentIndex(
                next(i for i in range(tabs.count()) if tabs.tabText(i) == "Tracking")
            )
        phase("B_diagnostics", False)
        phase("C_diagnostics_effects", True)
        voice = subprocess.Popen(
            [
                sys.executable,
                str(ROOT / "scripts" / "voice_probe_015.py"),
                "--json",
                str(tmp / "voice.json"),
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wait(6000)  # the two voice peers connect and exchange audio
        phase("D_diagnostics_effects_voice", True)
        results["D_diagnostics_effects_voice"]["voice_probe_running"] = voice.poll() is None
    finally:
        if voice is not None and voice.poll() is None:
            voice.terminate()
        player.shutdown()
        window.stop_camera()
        window.close()
        app.processEvents()
        shutil.rmtree(tmp, ignore_errors=True)  # only this run's generated files
    report = {
        "seconds_per_phase": args.seconds,
        "phases": results,
        "effect": effect.id,
        "camera": "replay of the public sample photograph, real hand landmarker"
        if args.replay
        else "physical webcam, real hand landmarker",
        "rgb_feedback_changes": window.hand_feedback.changes,
    }
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
