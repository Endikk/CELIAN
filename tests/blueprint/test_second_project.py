"""A second project leaves nothing of the golden repo in its render (spec 002, T091; FR-012; SC-006).

`second-project.yaml` names another project. Its render holds the string
`saas-b2b` in no file except `.copier-answers.yml` and `celian.lock.yaml`, and
each variable of the inventory carries the value of the second spec: the
golden value is nowhere, the value of the second spec is somewhere.

`targets` is left out of the second check: its scan finds the paths of the
layers, and the second spec names both layers, as the golden spec does.
"""

from __future__ import annotations

import re
from typing import Any

import pytest
import yaml
from golden_compare import DEPENDS_ON_THE_COMMIT, files_matching, values_of
from inventory_support import load_inventory, variables_of
from render import EXAMPLES, rendered, tree

SECOND_SPEC = EXAMPLES / "second-project.yaml"
GOLDEN_NAME = "saas-b2b"
# A link into the tree of CELIAN at a fixed commit (D27, spec 003) names the
# folders of CELIAN, such as specs/001-golden-repo-saas-b2b: a name of a folder
# of CELIAN, not of the project, left out of the scan. Any other place still counts.
CELIAN_LINK = re.compile(rb"https://github\.com/Endikk/CELIAN/(?:blob|tree)/[0-9a-f]{40}/[^\s)>\]`]*")


def _without_celian_links(built: dict[str, bytes]) -> dict[str, bytes]:
    return {name: CELIAN_LINK.sub(b"", data) for name, data in built.items()}


@pytest.fixture(scope="module")
def inventory() -> dict[str, Any]:
    return load_inventory()


@pytest.fixture(scope="module")
def spec() -> dict[str, Any]:
    return yaml.safe_load(SECOND_SPEC.read_text(encoding="utf-8"))


def _per_variable() -> list[str]:
    return sorted(
        name
        for name, entry in variables_of(load_inventory()).items()
        if entry.get("origin") == "spec" and "scan" in entry and entry.get("scan_scope") != "common-always"
    )


def test_the_helper_finds_a_string_and_skips_the_ignored_files() -> None:
    built = {"a": b"saas-b2b", "b": b"other", ".copier-answers.yml": b"saas-b2b"}
    assert files_matching(built, GOLDEN_NAME, DEPENDS_ON_THE_COMMIT) == ["a"]



def test_a_link_into_celian_at_a_commit_is_left_out_and_nothing_else() -> None:
    """D27 (spec 003): a link into the tree of CELIAN names a folder of CELIAN."""
    sha = "0" * 40
    built = {
        "a": f"[x](https://github.com/Endikk/CELIAN/tree/{sha}/specs/001-golden-repo-saas-b2b)".encode(),
        "b": f"[x](https://github.com/Endikk/CELIAN/tree/{sha}/specs/x) saas-b2b".encode(),
        "c": b"https://github.com/Endikk/CELIAN/tree/main/saas-b2b",
    }
    assert files_matching(_without_celian_links(built), GOLDEN_NAME, DEPENDS_ON_THE_COMMIT) == ["b", "c"]

def test_the_helper_reads_a_list_field_as_strings() -> None:
    assert values_of({"project": {"owners": ["@a", "@b"]}}, "project.owners") == ["@a", "@b"]
    assert values_of({"project": {"name": "n"}}, "project.name") == ["n"]


@pytest.mark.usefixtures("isolated_environment")
def test_the_render_of_the_second_spec_holds_no_golden_name() -> None:
    found = files_matching(_without_celian_links(tree(rendered(SECOND_SPEC))), GOLDEN_NAME, DEPENDS_ON_THE_COMMIT)
    assert found == [], f"{len(found)} file(s) still name {GOLDEN_NAME}:\n" + "\n".join(found)


@pytest.mark.usefixtures("isolated_environment")
@pytest.mark.parametrize("name", _per_variable())
def test_each_variable_carries_the_value_of_the_second_spec(
    name: str, inventory: dict[str, Any], spec: dict[str, Any]
) -> None:
    entry = variables_of(inventory)[name]
    built = _without_celian_links(tree(rendered(SECOND_SPEC)))
    stale = files_matching(built, entry["scan"], DEPENDS_ON_THE_COMMIT)
    assert stale == [], f"{name}: the golden value is still in {len(stale)} file(s):\n" + "\n".join(stale)
    for value in values_of(spec, entry["spec_field"]):
        holders = files_matching(built, re.escape(value), DEPENDS_ON_THE_COMMIT)
        assert holders, f"{name}: the value {value!r} of the second spec is in no file of the render"
