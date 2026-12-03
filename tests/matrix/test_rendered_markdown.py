"""The Markdown that a render writes passes the rules of the repository (spec 002, T094).

The golden repo is a render and is never edited by hand, so the lint hooks
(`end-of-file-fixer`, `markdownlint-cli2`) can only be satisfied by the
templates. Each of the five combinations must give files that those hooks leave
alone: one newline at the end, no run of blank lines, no bare address.
"""

from __future__ import annotations

import importlib.util
import re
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
    loaded = importlib.util.spec_from_file_location("blueprint_conftest_markdown", path)
    assert loaded is not None and loaded.loader is not None
    module = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(module)
    return module.isolated_environment


isolated_environment = _blueprint_fixture()
pytestmark = pytest.mark.usefixtures("isolated_environment")

SPECS = ["local-lite.yaml", "local-standard.yaml", "both-lite.yaml", "golden.yaml", "gcp-only.yaml"]
FILES = ["README.md", "docs/blueprint.md", "docs/architecture.md"]
CODE_SPAN = re.compile(r"`[^`]*`")
WRAPPED_ADDRESS = re.compile(r"<https?://[^>\s]*>|\]\(https?://[^)\s]*\)")
BARE_ADDRESS = re.compile(r"https?://")


def _prose_lines(text: str) -> list[tuple[int, str]]:
    """The lines outside code fences, with their numbers, code spans and wrapped addresses removed."""
    kept: list[tuple[int, str]] = []
    in_fence = False
    for number, line in enumerate(text.splitlines(), start=1):
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            kept.append((number, WRAPPED_ADDRESS.sub("", CODE_SPAN.sub("", line))))
    return kept


def _text(spec: str, name: str) -> str:
    path = rendered(EXAMPLES / spec) / name
    if not path.is_file():
        pytest.skip(f"{name} is not part of the render of {spec}")
    return path.read_text(encoding="utf-8")


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize("name", FILES)
def test_the_file_ends_with_exactly_one_newline(spec: str, name: str) -> None:
    text = _text(spec, name)

    assert text.endswith("\n") and not text.endswith("\n\n"), repr(text[-20:])


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize("name", FILES)
def test_the_file_has_no_run_of_blank_lines(spec: str, name: str) -> None:
    lines = _text(spec, name).split("\n")

    runs = [number for number in range(1, len(lines)) if not lines[number].strip() and not lines[number - 1].strip()]

    assert runs == [], f"blank line repeated at line(s) {[number + 1 for number in runs]}"


@pytest.mark.parametrize("spec", SPECS)
@pytest.mark.parametrize("name", FILES)
def test_the_file_writes_no_bare_address(spec: str, name: str) -> None:
    lines = _prose_lines(_text(spec, name))

    bare = [number for number, line in lines if BARE_ADDRESS.search(line)]

    assert bare == [], f"bare address at line(s) {bare}"
