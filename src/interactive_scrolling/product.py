"""Product-level feature availability (Brief 013, CP 100.5).

Gaze (screen gaze estimate, calibration, point / trail / heatmap and gaze sharing) is research
and not ready to be offered as a finished feature. Development builds keep it; a public build
hides it completely:

* ``product_flags.json`` next to the executable (frozen build) or next to this package, e.g.
  ``{"gaze": false}`` - written by ``scripts/build.ps1 -PublicBuild``;
* the environment variable ``INTERACTIVE_SCROLLING_GAZE`` (``0`` / ``1``) overrides it.

When gaze is unavailable nothing of it runs: no gaze engine, no face inference for gaze, no
calibration windows, no gaze messages sent (sharing consent stays off, so a friend's app sees
"not sharing"), and the saved calibration is neither read nor shown. The eye analytics and the
clown effect, which use the same face model for other purposes, are unaffected.
"""

from __future__ import annotations

import json
import os
import sys
from functools import cache
from pathlib import Path

FLAGS_FILE = "product_flags.json"
GAZE_ENV = "INTERACTIVE_SCROLLING_GAZE"


def _flags_paths() -> list[Path]:
    paths = [Path(__file__).with_name(FLAGS_FILE)]
    if getattr(sys, "frozen", False):
        paths.insert(0, Path(sys.executable).with_name(FLAGS_FILE))
    return paths


@cache
def _flags() -> dict:
    for path in _flags_paths():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            return data
    return {}


def gaze_available() -> bool:
    value = os.environ.get(GAZE_ENV, "").strip().lower()
    if value in ("0", "false", "off", "no"):
        return False
    if value in ("1", "true", "on", "yes"):
        return True
    return _flags().get("gaze", True) is not False


def reset_cache() -> None:
    """For tests: re-read the flags file."""
    _flags.cache_clear()
