"""The C4 diagrams of the five combinations, read in the render (spec 002, T087; FR-014; SC-007).

T083 and T084 test the module `celian.c4` on a resolved spec. This file tests
what a project holds: `docs/architecture.md` of each render. It must carry the
context diagram and one container diagram per target the spec names, each block
passing the structure check of T084, each block equal to the text of the module
(so the template adds nothing and loses nothing), and no section for a target
that is not named. The template names no service: the names come from the
catalog (principle II).

Whether GitHub draws the blocks is not tested here (T088, Lucas).
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest
from celian.c4 import c4_containers_gcp, c4_containers_local, c4_context
from celian.catalog import load_catalog
from celian.resolve import resolve
from celian.strict_yaml import load_spec

BLUEPRINT_TESTS = Path(__file__).resolve().parents[1] / "blueprint"
CLI_TESTS = Path(__file__).resolve().parents[1] / "cli"
for folder in (BLUEPRINT_TESTS, CLI_TESTS):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from celian_catalog_testing import REAL_CATALOG, REPO  # noqa: E402
from render import EXAMPLES, rendered  # noqa: E402
from test_c4_structure import check  # noqa: E402  (the structure check of T084)


def _blueprint_fixture():
    """The `isolated_environment` fixture of tests/blueprint/conftest.py, reused as it is."""
    path = BLUEPRINT_TESTS / "conftest.py"
    loaded = importlib.util.spec_from_file_location("blueprint_conftest_c4", path)
    assert loaded is not None and loaded.loader is not None
    module = importlib.util.module_from_spec(loaded)
    loaded.loader.exec_module(module)
    return module.isolated_environment


isolated_environment = _blueprint_fixture()
pytestmark = pytest.mark.usefixtures("isolated_environment")

TEMPLATE = REPO / "blueprints" / "saas-b2b" / "docs" / "architecture.md.jinja"
ARCHITECTURE = "docs/architecture.md"
FENCE = re.compile(r"```mermaid\n(.*?)\n```", re.DOTALL)
HEADING = re.compile(r"^#{1,6} (.+)$", re.MULTILINE)
COMBINATIONS = {
    "local-lite": ("local-lite.yaml", ("local",)),
    "local-standard": ("local-standard.yaml", ("local",)),
    "both-lite": ("both-lite.yaml", ("local", "gcp")),
    "both-standard": ("golden.yaml", ("local", "gcp")),
    "gcp-only": ("gcp-only.yaml", ("gcp",)),
}
ALL = sorted(COMBINATIONS)
CONTAINER_FUNCTIONS = {"local": c4_containers_local, "gcp": c4_containers_gcp}


def _spec_path(name: str) -> Path:
    return EXAMPLES / COMBINATIONS[name][0]


def _text(name: str) -> str:
    return (rendered(_spec_path(name)) / ARCHITECTURE).read_text(encoding="utf-8")


def _blocks(name: str) -> list[str]:
    return FENCE.findall(_text(name))


def _expected(name: str) -> list[str]:
    path = _spec_path(name)
    loaded = load_spec(path, path.name)
    result = resolve(loaded.data, load_catalog(REAL_CATALOG), path.name)
    assert result.ok, [one.render() for one in result.findings]
    targets = COMBINATIONS[name][1]
    texts = [c4_context(loaded.data, result)]
    texts.extend(CONTAINER_FUNCTIONS[target](loaded.data, result) for target in targets)
    return [text.rstrip("\n") for text in texts]


@pytest.mark.parametrize("name", ALL)
def test_the_render_holds_the_architecture_file(name: str) -> None:
    assert _text(name).strip()


@pytest.mark.parametrize("name", ALL)
def test_the_render_holds_one_context_and_one_container_block_per_target(name: str) -> None:
    blocks = _blocks(name)

    firsts = [block.splitlines()[0] for block in blocks]

    targets = COMBINATIONS[name][1]
    assert firsts == ["C4Context"] + ["C4Container"] * len(targets)


@pytest.mark.parametrize("name", ALL)
def test_every_block_passes_the_structure_check(name: str) -> None:
    for block in _blocks(name):
        diagram = block.splitlines()[0]
        assert check(block, diagram) == [], block


@pytest.mark.parametrize("name", ALL)
def test_every_block_equals_the_text_of_the_module(name: str) -> None:
    assert _blocks(name) == _expected(name)


@pytest.mark.parametrize("name", ALL)
def test_each_container_block_sits_under_a_section_titled_with_its_target(name: str) -> None:
    text = _text(name)
    targets = COMBINATIONS[name][1]

    for target in targets:
        position = text.index(f"\n## Conteneurs, cible {target}\n")
        assert "```mermaid\nC4Container" in text[position:].split("\n## ", 2)[1]


@pytest.mark.parametrize("name", ALL)
def test_a_missing_target_leaves_no_section_and_no_empty_block(name: str) -> None:
    text = _text(name)
    targets = COMBINATIONS[name][1]

    for target in {"local", "gcp"} - set(targets):
        assert f"cible {target}" not in text
    assert "```mermaid\n\n```" not in text
    assert "```mermaid\n```" not in text
    assert len(FENCE.findall(text)) == len(targets) + 1


@pytest.mark.parametrize("name", ALL)
def test_the_render_never_names_the_gcp_project_id(name: str) -> None:
    path = _spec_path(name)
    data = load_spec(path, path.name).data
    project_id = (data.get("gcp") or {}).get("project_id")

    if project_id:
        assert project_id not in _text(name)


@pytest.mark.parametrize("name", ALL)
def test_the_render_is_the_same_twice(name: str) -> None:
    assert _text(name) == _text(name)
    assert _blocks(name) == _expected(name)


def test_the_template_names_no_service_of_the_catalog() -> None:
    template = TEMPLATE.read_text(encoding="utf-8")
    catalog = load_catalog(REAL_CATALOG)
    names = {
        service
        for entry in catalog.entries.values()
        for service in _services(entry)
    }

    found = sorted(
        name for name in names if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", template)
    )

    assert names, "the catalog yields no service name: the test would prove nothing"
    assert found == []


def _services(entry: object) -> list[str]:
    """Every `service` string held by an entry of the catalog, whatever its depth."""
    found: list[str] = []
    stack = [entry]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            stack.extend(item.values())
            found.extend(v for k, v in item.items() if k == "service" and isinstance(v, str))
        elif isinstance(item, (list, tuple)):
            stack.extend(item)
        elif hasattr(item, "__dict__"):
            stack.extend(vars(item).values())
            found.extend(
                v for k, v in vars(item).items() if k == "service" and isinstance(v, str)
            )
    return found
