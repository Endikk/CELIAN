"""Who owns each file of the render (spec 002, T066; FR-013; R-11; RS-05).

Every file of the complete render is ranked `project` or `blueprint` by the
inventory. `_skip_if_exists` of copier.yml is the list of the project files,
the inventory's own list (a root file is anchored by a slash, so that
`README.md` does not catch `gcp/README.md`). No file is in both lists:
a file is skipped exactly when the project owns it.
"""

from __future__ import annotations

from typing import Any

import pytest
import yaml
from inventory_render import rendered_map, rendered_only_of, skip_patterns, skipped_paths
from inventory_support import golden_files, load_inventory
from render import EXAMPLES, REPO, rendered, tree

pytestmark = pytest.mark.usefixtures("isolated_environment")

GOLDEN_SPEC = EXAMPLES / "golden.yaml"
SHOWN = 25


@pytest.fixture(scope="module")
def inventory() -> dict[str, Any]:
    return load_inventory()


@pytest.fixture(scope="module")
def files() -> list[str]:
    return golden_files()


def _config() -> dict[str, Any]:
    path = REPO / "copier.yml"
    assert path.is_file(), "copier.yml is missing at the root of the repository"
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def test_skip_if_exists_is_the_project_list_of_the_inventory(inventory: dict[str, Any]) -> None:
    listed = _config().get("_skip_if_exists")
    assert isinstance(listed, list) and listed
    assert len(listed) == len(set(listed)), "a pattern is listed twice"
    assert sorted(listed) == sorted(skip_patterns(inventory))


def test_a_file_is_skipped_exactly_when_the_project_owns_it(files: list[str], inventory: dict[str, Any]) -> None:
    mapping = rendered_map(files, inventory)
    skipped = skipped_paths(sorted(mapping), _config()["_skip_if_exists"])
    wrong = sorted(
        path for path, owner in mapping.items() if (path in skipped) != (owner == "project")
    )
    assert wrong == [], f"{len(wrong)} files in the wrong list, first: {wrong[:SHOWN]}"


def test_every_file_of_the_complete_render_is_ranked(files: list[str], inventory: dict[str, Any]) -> None:
    ranked = rendered_map(files, inventory)
    unranked = sorted(set(tree(rendered(GOLDEN_SPEC))) - set(ranked))
    assert unranked == [], f"{len(unranked)} files in no list, first: {unranked[:SHOWN]}"


def test_the_files_that_a_render_always_holds_are_there(inventory: dict[str, Any]) -> None:
    required = {entry["path"] for entry in rendered_only_of(inventory) if entry["required"]}
    missing = sorted(required - set(tree(rendered(GOLDEN_SPEC))))
    assert missing == []
