# ruff: noqa: E501 - usage and refusal text
"""Brief 015 (M131): open the annotation window for a research recording.

Usage (PowerShell): .venv\\Scripts\\python.exe scripts\research_annotate_015.py research_recordings\\<id>
"""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    target = Path(sys.argv[1])
    from interactive_scrolling.research.dataset import holdout_of

    if holdout_of(target):
        print(
            "refused: independent holdouts are not opened for annotation before their frozen evaluation"
        )
        return 2
    from PySide6.QtWidgets import QApplication

    from interactive_scrolling.research.annotator import Annotator

    app = QApplication(sys.argv[:1])
    window = Annotator(target)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
