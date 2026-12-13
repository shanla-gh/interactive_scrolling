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
import re
import sys
from functools import cache
from pathlib import Path

FLAGS_FILE = "product_flags.json"
GAZE_ENV = "INTERACTIVE_SCROLLING_GAZE"
APP_ID_ENV = "INTERACTIVE_SCROLLING_APP_ID"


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


def app_identity() -> str | None:
    """Brief 015 (M119): the application identifier the YouTube embedded player must receive in
    the HTTP ``Referer`` (YouTube Required Minimum Functionality: for Windows apps outside a
    store, the ``Name`` of the package identity). ``None`` until a real package identity exists
    (``product_flags.json`` ``"youtube_app_id"`` written by an identity-packaged build, or
    ``INTERACTIVE_SCROLLING_APP_ID``). Never invented: without it the player keeps its local
    page origin and the documented identification is **missing** (docs/PLAYER_IDENTITY_015.md)."""
    value = os.environ.get(APP_ID_ENV) or _flags().get("youtube_app_id")
    if not isinstance(value, str):
        return None
    value = value.strip()
    import re

    return value if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.\-]{2,49}", value) else None


def reset_cache() -> None:
    """For tests: re-read the flags file."""
    _flags.cache_clear()


def release_stage(version: str) -> str:
    """``alpha``, ``beta``, ``release candidate`` or ``release`` from a PEP 440 version string
    (Brief 016A: 0.16.0a1 is an alpha; the UI said "beta" for every version)."""
    match = re.search(r"\d(a|b|rc)\d+", version)
    if match is None:
        return "release"
    return {"a": "alpha", "b": "beta", "rc": "release candidate"}[match.group(1)]
