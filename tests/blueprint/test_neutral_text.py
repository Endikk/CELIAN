"""The blueprint names neither its author nor the internal roles of CELIAN (spec 002, D20).

A generated project belongs to its team. Its files do not name the person who
runs CELIAN, the roles of the CELIAN agents (`[DSI]`, `[SECU]`, ...), nor "the
DSI" as the source of a rule: a neutral wording ("the project team", "the
security reviewer") takes their place. References to documents of CELIAN (ADR,
specs, research, gaps) stay: they are documentary (D6) and name no person.

The tree is read as text, templates included, so that a name cannot hide in a
branch that no render takes.
"""

from __future__ import annotations

import re
from pathlib import Path

from render import BLUEPRINT, REPO

ROOT = REPO / BLUEPRINT
ROLES = "DSI|PO|ARCHI|DEV|OPS|SECU|FINOPS|QA|BENCH|DOC"
INTERNAL = re.compile(rf"Lucas|\[({ROLES})\]|\bDSI\b|\b(SECU|FINOPS)\b")
# The vendored bytes are not text of the blueprint (sums pin them).
VENDORED = "vendor"
SHOWN = 25


def _texts() -> list[Path]:
    return [
        path
        for path in sorted(ROOT.rglob("*"))
        if path.is_file()
        and VENDORED not in path.relative_to(ROOT).parts
    ]


def test_the_blueprint_tree_is_not_empty() -> None:
    assert len(_texts()) > 100


def test_no_file_of_the_blueprint_names_lucas_or_an_internal_role() -> None:
    found: list[str] = []
    for path in _texts():
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            if INTERNAL.search(line):
                found.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()[:100]}")
    assert found == [], f"{len(found)} lines name an internal role:\n" + "\n".join(found[:SHOWN])
