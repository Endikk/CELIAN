"""The README of a generated project lists the open fields (spec 002, T109; E5b-13, E5b-18; ADR-022).

[SECU] review of wave 1, 2026-12-02: `auth-policy` (cache on gcp) and
`nonroot-uid` do not block, so an apply could leave without a guard if the
README forgot them. The list is mandatory in the README of the project, under
the heading "À faire avant le premier apply", one line per entry with the
brick, the target, the field and the owner in its neutral wording (D20,
tests/cli/test_neutral_open_fields.py). The test renders the real blueprint
(copier.yml and blueprints/saas-b2b of the working tree) and fails when an entry
of `Resolution.open_fields` is missing from that section.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest
from celian.catalog import load_catalog
from celian.neutral import neutral_owner
from celian.resolve import OpenField, resolve
from celian.strict_yaml import load_spec
from celian_catalog_testing import REAL_CATALOG

pytestmark = pytest.mark.usefixtures("isolated_environment")

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "schema" / "examples" / "valid"
HEADING = "## À faire avant le premier apply"
SPECS = ["golden.yaml", "gcp-only.yaml", "local-standard.yaml", "local-lite.yaml"]


def _blueprint_render() -> ModuleType:
    """The render helper of tests/blueprint, loaded by path: the two folders do not share a module path."""
    path = REPO / "tests" / "blueprint" / "render.py"
    spec = importlib.util.spec_from_file_location("blueprint_render_helper", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _open_fields(name: str) -> tuple[OpenField, ...]:
    spec = load_spec(EXAMPLES / name, name).data
    return resolve(spec, load_catalog(REAL_CATALOG), name).open_fields


def _section(readme: str) -> list[str]:
    """The lines under the heading, up to the next level-2 heading."""
    lines = readme.splitlines()
    assert HEADING in lines, f"README.md has no section {HEADING!r}"
    start = lines.index(HEADING) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return lines[start:end]


def _has_line(section: list[str], one: OpenField) -> bool:
    wanted = (one.brick, one.target, one.field, neutral_owner(one.owner))
    return any(all(re.search(rf"(?<![\w-]){re.escape(word)}(?![\w-])", line) for word in wanted) for line in section)


@pytest.fixture(scope="module")
def helper() -> ModuleType:
    return _blueprint_render()


@pytest.mark.parametrize("name", SPECS)
def test_the_readme_lists_every_open_field_of_the_resolution(helper: ModuleType, name: str) -> None:
    expected = _open_fields(name)
    readme = (helper.rendered(EXAMPLES / name) / "README.md").read_text(encoding="utf-8")

    section = _section(readme)
    missing = [f"{one.brick} {one.target} {one.field} {neutral_owner(one.owner)}" for one in expected if not _has_line(section, one)]
    assert missing == [], f"README.md omits {len(missing)} open field(s): {missing}"


def test_the_golden_spec_has_the_two_fields_that_the_review_names() -> None:
    fields = {(one.brick, one.target, one.field) for one in _open_fields("golden.yaml")}
    assert ("cache", "gcp", "auth-policy") in fields
    assert any(field == "nonroot-uid" for _brick, _target, field in fields)


def test_the_readme_of_the_project_names_the_project_and_points_to_the_blueprint_page(helper: ModuleType) -> None:
    spec = load_spec(EXAMPLES / "golden.yaml", "golden").data
    readme = (helper.rendered(EXAMPLES / "golden.yaml") / "README.md").read_text(encoding="utf-8")

    assert spec["project"]["name"] in readme
    assert spec["project"]["description"] in readme
    assert "docs/blueprint.md" in readme
    assert "task up" in readme


def test_a_spec_without_open_fields_still_gets_the_section(helper: ModuleType) -> None:
    """An empty list is said, so the reader knows that the section was not forgotten."""
    empty = [name for name in SPECS if not _open_fields(name)]
    for name in empty:
        readme = (helper.rendered(EXAMPLES / name) / "README.md").read_text(encoding="utf-8")
        assert HEADING in readme.splitlines()
