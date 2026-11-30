"""Reduced Motion (Brief 015, M134 CP 134.8): follow Windows' "Animation effects" setting.

Windows: Settings > Accessibility > Visual effects > Animation effects
(``SPI_GETCLIENTAREAANIMATION``). When it is off, the app moves things instantly instead of
animating them. ``INTERACTIVE_SCROLLING_REDUCED_MOTION=1`` forces it (tests, other systems).
"""

from __future__ import annotations

import os
import sys
import time

ENV = "INTERACTIVE_SCROLLING_REDUCED_MOTION"
SPI_GETCLIENTAREAANIMATION = 0x1042
_CACHE_S = 5.0
_cached: tuple[float, bool] | None = None


def reduced_motion() -> bool:
    global _cached
    forced = os.environ.get(ENV)
    if forced is not None:
        return forced not in ("", "0", "false")
    now = time.monotonic()
    if _cached is not None and now - _cached[0] < _CACHE_S:
        return _cached[1]
    value = False
    if sys.platform == "win32":
        import ctypes

        enabled = ctypes.c_int(1)
        ok = ctypes.windll.user32.SystemParametersInfoW(
            SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(enabled), 0
        )
        value = bool(ok) and not enabled.value
    _cached = (now, value)
    return value
