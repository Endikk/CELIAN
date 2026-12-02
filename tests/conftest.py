"""Put cli/src on the import path, so that tests import `celian` without installing it.

pytest runs from the repository root and does not read cli/pyproject.toml
(spec 002, T006).
"""

from __future__ import annotations

import sys
from pathlib import Path

_SOURCES = str(Path(__file__).resolve().parents[1] / "cli" / "src")
if _SOURCES not in sys.path:
    sys.path.insert(0, _SOURCES)
