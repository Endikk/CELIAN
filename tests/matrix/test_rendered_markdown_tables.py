"""Every Markdown table of a render ends before the next paragraph (spec 004, T021).

A Jinja condition that holds the blank line after a table drops it on the
renders without that target: the next paragraph then sticks to the last row,
and markdownlint of the render reads it as a row without pipes (MD055, MD056).
`matrix-ci (local-lite)` and `matrix-ci (local-standard)` found it in
`docs/blueprint.md` on the PR of the first lot of phase 5. This test sees it
without Node: outside a fenced block, a table row is followed by another row,
a blank line or the end of the file.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

BLUEPRINT_TESTS = Path(__file__).resolve().parents[1] / "blueprint"
if str(BLUEPRINT_TESTS) not in sys.path:
    sys.path.insert(0, str(BLUEPRINT_TESTS))

from render import EXAMPLES, rendered  # noqa: E402


def _blueprint_fixture():
    """The `isolated_environment` fixture of tests/blueprint/conftest.py, reused as it is."""
    path = BLUEPRINT_TESTS / "conftest.py"
    loaded = importlib.util.spec_from_file_location("blueprint_conftest_tables", path)
    assert loaded is not None and loaded.loader is not None
    module = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(module)
    return module.isolated_environment


isolated_environment = _blueprint_fixture()
pytestmark = pytest.mark.usefixtures("isolated_environment")

SPECS = ["local-lite.yaml", "local-standard.yaml", "both-lite.yaml", "golden.yaml", "gcp-only.yaml"]
FENCE = ("```", "~~~")


def _rows_without_end(text: str) -> list[int]:
    """Line numbers (from 1) of the table rows followed by a line that is not a row nor blank."""
    lines = text.splitlines()
    fenced = False
    found = []
    for number, line in enumerate(lines, start=1):
        if line.lstrip().startswith(FENCE):
            fenced = not fenced
            continue
        if fenced or not line.startswith("|") or number == len(lines):
            continue
        following = lines[number]
        if following.strip() and not following.startswith("|"):
            found.append(number)
    return found


@pytest.mark.parametrize("spec", SPECS)
def test_every_table_is_closed_by_a_blank_line(spec: str) -> None:
    project = rendered(EXAMPLES / spec)

    wrong = []
    for path in sorted(project.rglob("*.md")):
        name = path.relative_to(project).as_posix()
        if name.startswith(".git/") or "/vendor/" in f"/{name}" or path.is_symlink():
            continue
        for number in _rows_without_end(path.read_text(encoding="utf-8")):
            wrong.append(f"{name}:{number}")

    assert wrong == [], f"a paragraph sticks to a table in the render of {spec}: {wrong}"
