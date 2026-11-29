"""Throw-away data folders for scripts that are removed when the script ends (Brief 012,
CP 90.5: earlier benchmark and screenshot runs left 219 small folders, 372 MB, in %TEMP%)."""

from __future__ import annotations

import atexit
import shutil
import tempfile
from pathlib import Path


def scratch(prefix: str) -> Path:
    path = Path(tempfile.mkdtemp(prefix=prefix))
    atexit.register(shutil.rmtree, path, ignore_errors=True)
    return path
