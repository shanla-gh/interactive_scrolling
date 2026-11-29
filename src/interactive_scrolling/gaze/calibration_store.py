"""A saved gaze calibration: model coefficients plus the geometry it is valid for.

Stored as ``gaze_calibration.json`` in the data folder: the fitted coefficients, the screen
(name, logical geometry, pixel ratio, physical size) and camera (device, resolution) used,
the date, and summary numbers. Never samples, landmarks, images or gaze positions.

A calibration predicts in the *calibration screen's* logical pixels; ``predict_global`` adds
the screen origin, so the point is in Qt's global logical coordinates, independent of where
the application window is or how the workspace is arranged. Resizing the window therefore
does not need a recalibration; a different screen, a changed display resolution or scaling,
or another camera does (``validity``).
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path

from interactive_scrolling.gaze.axis_model import AxisModel
from interactive_scrolling.gaze.features import GazeFeatures
from interactive_scrolling.gaze.models import PhysicalModel, RidgeModel, model_from_dict

FILE_NAME = "gaze_calibration.json"
VERSION = 1


@dataclass(frozen=True)
class ScreenInfo:
    name: str
    x: int
    y: int
    width: int
    height: int
    device_pixel_ratio: float
    physical_width_mm: float
    physical_height_mm: float

    @property
    def px_per_cm(self) -> float | None:
        """Logical pixels per centimetre from the reported physical size (None if unknown)."""
        if self.physical_width_mm <= 1:
            return None
        return self.width / (self.physical_width_mm / 10)


@dataclass(frozen=True)
class CameraInfo:
    index: int
    width: int
    height: int


@dataclass
class Calibration:
    model: AxisModel | PhysicalModel | RidgeModel
    screen: ScreenInfo
    camera: CameraInfo
    created: str
    summary: dict = field(default_factory=dict)
    """Calibration numbers (fit, cross-validation) and, after an accuracy check, evaluation."""

    @property
    def evaluation_median_px(self) -> float | None:
        value = self.summary.get("evaluation", {}).get("median_px")
        return float(value) if value is not None else None

    def predict_global(self, features: GazeFeatures) -> tuple[float, float] | None:
        local = self.model.predict(features)
        if local is None:
            return None
        return local[0] + self.screen.x, local[1] + self.screen.y

    def plausible(self, point: tuple[float, float]) -> bool:
        s = self.screen
        margin_x, margin_y = s.width * 1.0, s.height * 1.0
        return (
            s.x - margin_x <= point[0] <= s.x + s.width + margin_x
            and s.y - margin_y <= point[1] <= s.y + s.height + margin_y
        )

    def on_screen(self, point: tuple[float, float]) -> bool:
        s = self.screen
        return s.x <= point[0] < s.x + s.width and s.y <= point[1] < s.y + s.height

    def validity(self, screens: list[ScreenInfo], camera: CameraInfo | None) -> tuple[bool, str]:
        """Whether the calibration still applies; the reason when it does not."""
        match = next((s for s in screens if s.name == self.screen.name), None)
        if match is None:
            return False, "the screen used for calibration is not connected"
        same_size = (match.width, match.height) == (self.screen.width, self.screen.height)
        same_ratio = math.isclose(
            match.device_pixel_ratio, self.screen.device_pixel_ratio, rel_tol=0.01
        )
        if not (same_size and same_ratio):
            return False, "the screen resolution or scaling changed"
        if (match.x, match.y) != (self.screen.x, self.screen.y):
            return False, "the screen arrangement changed"
        if camera is not None and camera != self.camera:
            return False, "a different camera or camera resolution is in use"
        return True, ""

    def to_dict(self) -> dict:
        return {
            "version": VERSION,
            "model": self.model.to_dict(),
            "screen": asdict(self.screen),
            "camera": asdict(self.camera),
            "created": self.created,
            "summary": self.summary,
        }

    @classmethod
    def from_dict(cls, data: dict) -> Calibration:
        if data.get("version") != VERSION:
            raise ValueError("unsupported gaze calibration version")
        return cls(
            model=model_from_dict(data["model"]),
            screen=ScreenInfo(**data["screen"]),
            camera=CameraInfo(**data["camera"]),
            created=str(data["created"]),
            summary=dict(data.get("summary", {})),
        )


def load(folder: Path) -> Calibration | None:
    path = folder / FILE_NAME
    try:
        return Calibration.from_dict(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save(folder: Path, calibration: Calibration) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / FILE_NAME
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(calibration.to_dict(), indent=2), encoding="utf-8")
    tmp.replace(path)
    return path


def delete(folder: Path) -> bool:
    path = folder / FILE_NAME
    try:
        path.unlink()
        return True
    except FileNotFoundError:
        return False
