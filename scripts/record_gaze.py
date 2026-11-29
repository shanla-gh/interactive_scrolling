"""Gaze diagnostic recording for the Director (Brief 011). Close the app first (one camera).

A guided full-screen session on the screen this is started on, about 3 minutes:

1. calibration - 9 dots, then the centre dot while slowly moving the head;
2. evaluation - 12 other points in a shuffled order;
3. corners - 4 points near the screen corners;
4. transitions - fast alternation between two dots;
5. head moves, eyes fixed - keep looking at the centre dot while turning and moving the head;
6. blinks - look at the centre dot and blink several times;
7. look away - look away from the screen, then back at the centre dot;
8. distance - the centre dot while leaning back, then leaning in.

Every observation is saved as plain numbers: per eye the iris offset and openness, head angles,
face position and scale, the quality-gate decision, the segment and the target on screen. No
images, landmarks or video. The file goes to ``recordings/gaze/gaze_<id>.json`` (git-ignored),
is never overwritten, and its location is printed. A red frame shows while recording; Esc
stops and saves what was recorded.

Evaluate with: python scripts/evaluate_gaze_recording.py recordings/gaze/gaze_<id>.json
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

import cv2
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from interactive_scrolling.core.platform import disable_power_throttling
from interactive_scrolling.gaze import calibration as cal
from interactive_scrolling.gaze.features import extract, to_dict
from interactive_scrolling.vision.face_tracker import MediaPipeFaceTracker
from interactive_scrolling.vision.model_assets import FACE_MODEL

ROOT = Path(__file__).resolve().parents[1]
Step = tuple[str, str, tuple | None, float]


def protocol(width: int, height: int, rng: random.Random) -> list[Step]:
    """(segment, instruction, target in pixels or None, seconds)."""
    steps: list[Step] = []
    for u, v in cal.CALIBRATION_POINTS:
        steps.append(("calibration", "Look at the dot.", (u * width, v * height), 1.6))
    steps.append(
        (
            "calibration_sweep",
            "Keep looking at the dot and slowly move your head around.",
            (width / 2, height / 2),
            3.0,
        )
    )
    evaluation = [(u * width, v * height) for u, v in cal.EVALUATION_POINTS]
    rng.shuffle(evaluation)
    steps += [("evaluation", "Look at the dot.", p, 1.6) for p in evaluation]
    corners = [(0.05, 0.06), (0.95, 0.06), (0.05, 0.94), (0.95, 0.94)]
    steps += [("corners", "Look at the dot.", (u * width, v * height), 1.6) for u, v in corners]
    left, right = (0.25 * width, height / 2), (0.75 * width, height / 2)
    for i in range(8):
        steps.append(("transitions", "Follow the dot quickly.", left if i % 2 == 0 else right, 0.6))
    centre = (width / 2, height / 2)
    steps.append(
        (
            "head_moves_eyes_fixed",
            "Keep your eyes on the dot while turning and moving your head (left, right, up, down).",
            centre,
            6.0,
        )
    )
    steps.append(("blinks", "Look at the dot and blink several times.", centre, 4.0))
    steps.append(("look_away", "Look away from the screen (to the side or down).", None, 4.0))
    steps.append(("return", "Look back at the dot.", centre, 2.5))
    steps.append(
        ("distance_far", "Lean back (about 20 cm further away) and look at the dot.", centre, 4.0)
    )
    steps.append(("distance_near", "Lean in (closer than usual) and look at the dot.", centre, 4.0))
    return steps


class Recorder(QWidget):
    def __init__(self, camera: int, seed: int) -> None:
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.camera = cv2.VideoCapture(camera, cv2.CAP_MSMF)
        self.tracker = MediaPipeFaceTracker(FACE_MODEL.path())
        self.rng = random.Random(seed)
        self.steps: list = []
        self.index = -1
        self.started = 0.0
        self.samples: list[dict] = []
        self.aborted = False
        self.began = time.monotonic()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.setCursor(Qt.CursorShape.BlankCursor)

    def start(self) -> None:
        self.showFullScreen()
        self.steps = protocol(self.width(), self.height(), self.rng)
        self.next_step()
        self.timer.start(10)

    def next_step(self) -> None:
        self.index += 1
        self.started = time.monotonic()
        if self.index >= len(self.steps):
            self.timer.stop()
            self.close()
        self.update()

    def tick(self) -> None:
        if self.index >= len(self.steps):
            return
        ok, frame = self.camera.read()
        segment, _, target, seconds = self.steps[self.index]
        elapsed = time.monotonic() - self.started
        if ok:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w = rgb.shape[:2]
            face = self.tracker.process(rgb, int(time.monotonic() * 1000))
            features = extract(face, h / w)
            self.samples.append(
                {
                    "t": round(time.monotonic() - self.began, 3),
                    "step": self.index,
                    "segment": segment,
                    "since_s": round(elapsed, 3),
                    "target": [round(target[0], 1), round(target[1], 1)] if target else None,
                    "features": to_dict(features) if features is not None else None,
                }
            )
        if elapsed >= seconds:
            self.next_step()
        self.update()

    def keyPressEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.key() == Qt.Key.Key_Escape:
            self.aborted = True
            self.timer.stop()
            self.close()

    def paintEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(17, 18, 20))
        painter.setPen(QPen(QColor(229, 83, 75), 6))  # recording indicator
        painter.drawRect(QRectF(self.rect()).adjusted(3, 3, -3, -3))
        if 0 <= self.index < len(self.steps):
            _, text, target, _ = self.steps[self.index]
            if target is not None:
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(76, 195, 138))
                painter.drawEllipse(QPointF(*target), 13, 13)
                painter.setBrush(QColor(17, 18, 20))
                painter.drawEllipse(QPointF(*target), 4, 4)
            font = QFont()
            font.setPointSizeF(13)
            painter.setFont(font)
            painter.setPen(QColor(220, 222, 226))
            painter.drawText(
                QRectF(40, 30, self.width() - 80, 60),
                int(Qt.TextFlag.TextWordWrap),
                f"Recording ({self.index + 1}/{len(self.steps)}): {text}  Esc stops.",
            )
        painter.end()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "recordings" / "gaze")
    parser.add_argument(
        "--note", default="", help="free text stored with the recording, e.g. glasses"
    )
    args = parser.parse_args()
    disable_power_throttling()
    app = QApplication(sys.argv[:1])
    session = f"{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:6]}"
    recorder = Recorder(args.camera, seed=hash(session) & 0xFFFF)
    QTimer.singleShot(0, recorder.start)
    app.exec()
    recorder.camera.release()
    recorder.tracker.close()
    screen = app.primaryScreen() if recorder.screen() is None else recorder.screen()
    g = screen.geometry()
    size = screen.physicalSize()
    payload = {
        "session": session,
        "purpose": "Director gaze diagnostic recording (local, never committed)",
        "complete": not recorder.aborted,
        "note": args.note,
        "screen": {
            "width": g.width(),
            "height": g.height(),
            "device_pixel_ratio": screen.devicePixelRatio(),
            "physical_width_mm": size.width(),
            "physical_height_mm": size.height(),
        },
        "samples": recorder.samples,
    }
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / f"gaze_{session}.json"
    if path.exists():  # never overwrite
        path = args.output_dir / f"gaze_{session}_{uuid.uuid4().hex[:4]}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    print(f"saved {len(recorder.samples)} observations to {path}")
    return 0 if not recorder.aborted else 1


if __name__ == "__main__":
    raise SystemExit(main())
