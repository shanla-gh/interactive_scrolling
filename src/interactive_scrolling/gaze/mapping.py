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


def browser_video_rect(
    video_rect: tuple[float, float, float, float],
    window: tuple[float, float, float, float, float, float, float],
    screen_dpr: float,
) -> tuple[float, float, float, float]:
    """Brief 013: the Short shown in a browser window, in Qt's global logical pixels.

    ``video_rect`` is the Short in viewport CSS pixels; ``window`` is (screenX, screenY,
    outerWidth, outerHeight, innerWidth, innerHeight, devicePixelRatio) from the page. Window
    position and outer size are device-independent pixels (Qt's logical pixels on Windows);
    CSS pixels are scaled by the browser zoom, which is ``devicePixelRatio / screen_dpr``. The
    page area sits at the bottom of the window, centred horizontally inside the window frame.
    Accurate to the browser's window-frame width (a few pixels).
    """
    x, y, w, h = video_rect
    sx, sy, ow, oh, iw, ih, dpr = window
    zoom = dpr / max(screen_dpr, 1e-6)
    page_w, page_h = iw * zoom, ih * zoom
    border = max(0.0, (ow - page_w) / 2)
    top = max(0.0, oh - page_h - border)
    return (sx + border + x * zoom, sy + top + y * zoom, w * zoom, h * zoom)
