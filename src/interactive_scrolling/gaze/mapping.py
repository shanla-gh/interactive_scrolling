"""Coordinate systems between the camera and the visible Short (Brief 011, M69).

1. camera image - normalized landmark coordinates of the unmirrored frame (features.py);
2. eye / face relative - iris offsets in eye widths, head angles (features.py);
3. screen - the calibration screen's logical pixels (models predict these);
4. global logical - Qt's virtual desktop in logical pixels (calibration adds the screen
   origin); never physical device pixels, so Windows scaling does not change the mapping;
5. widget - the preview widget's logical pixels (``widget.mapFromGlobal``);
6. video content - the 9:16 rectangle the Short is actually drawn in
   (``PreviewView.frame_rect()``), excluding empty margins;
7. normalized video - u, v in [0, 1] relative to that rectangle.

``to_video`` returns the normalized position and whether it lies inside the video; a point
outside the video is *valid gaze outside the video*, which callers keep apart from invalid
gaze (no point at all).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class VideoPoint:
    u: float
    v: float
    inside: bool


def to_video(
    point_global: tuple[float, float],
    widget_origin_global: tuple[float, float],
    video_rect: tuple[float, float, float, float],
) -> VideoPoint | None:
    """Global logical point -> normalized video coordinates (``None`` for an empty video
    rectangle)."""
    x, y, w, h = video_rect
    if w <= 0 or h <= 0:
        return None
    wx = point_global[0] - widget_origin_global[0]
    wy = point_global[1] - widget_origin_global[1]
    u = (wx - x) / w
    v = (wy - y) / h
    return VideoPoint(u, v, 0.0 <= u <= 1.0 and 0.0 <= v <= 1.0)


def from_video(
    u: float, v: float, video_rect: tuple[float, float, float, float]
) -> tuple[float, float]:
    """Normalized video coordinates -> widget coordinates (for drawing)."""
    x, y, w, h = video_rect
    return x + u * w, y + v * h
