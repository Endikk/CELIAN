"""What the inventory says about the render, not only about the golden (spec 002, step 8; FR-012, FR-013).

Decisions of the DSI of 2026-12-02:

- D5: the README is split. `README.md` is short and belongs to the project;
  the text of the golden README becomes `docs/blueprint.md`, which belongs to
  the blueprint (`rendered_as` on the golden pattern).
- D8: a file marked `only_profile` is rendered only when the local target is
  named and the profile matches; a gcp-only render holds none of them.
- the files that exist in a render and not in the golden repo are listed under
  `rendered_only`, with their owner.
- `_skip_if_exists` of copier.yml is the list of the files that the project
  owns. A root file is anchored with a slash: without it, a name with no slash
  matches at any depth (gitignore syntax, Copier 9.19.1, `_main.py`).
"""

from __future__ import annotations

from typing import Any

import pytest
from inventory_render import (
    expected_render,
    project_paths,
    rendered_map,
    rendered_only_of,
    rendered_only_problems,
    renders,
    skip_patterns,
    skipped_paths,
)
from inventory_support import classify, golden_files, load_inventory
from render import EXAMPLES, rendered, tree

BOTH = ["local", "gcp"]


@pytest.fixture(scope="module")
def inventory() -> dict[str, Any]:
    return load_inventory()


@pytest.fixture(scope="module")
def files() -> list[str]:
    return golden_files()


def _pattern(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"paths": ["**"], "layer": "common", "owner": "blueprint", "template": False, "why": "t"}
    base.update(changes)
    return base


# D8: which files a render holds.


def test_a_file_of_the_standard_profile_needs_the_local_target_and_the_profile() -> None:
    standard = _pattern(layer="local", only_profile="standard")
    assert renders(standard, BOTH, "standard")
    assert renders(standard, ["local"], "standard")
    assert not renders(standard, BOTH, "lite")
    assert not renders(standard, ["local"], "lite")


def test_a_gcp_only_render_holds_no_file_of_a_profile() -> None:
    assert not renders(_pattern(layer="local", only_profile="standard"), ["gcp"], None)
    assert not renders(_pattern(only_profile="standard"), ["gcp"], None)


def test_a_layer_file_needs_its_target() -> None:
    assert renders(_pattern(layer="gcp"), ["gcp"], None)
    assert not renders(_pattern(layer="gcp"), ["local"], "lite")
    assert not renders(_pattern(layer="local"), ["gcp"], None)


def test_a_file_for_two_targets_needs_both() -> None:
    both = _pattern(when_targets=BOTH)
    assert renders(both, BOTH, "lite")
    assert not renders(both, ["gcp"], None)
    assert not renders(both, ["local"], "lite")


def test_the_real_profile_files_follow_the_rule(files: list[str], inventory: dict[str, Any]) -> None:
    owned = {path: inventory["patterns"][index] for path, index in classify(files, inventory).items()}
    profile_files = [path for path, pattern in owned.items() if pattern.get("only_profile")]
    assert profile_files
    assert all(renders(owned[path], BOTH, "standard") for path in profile_files)
    assert not any(renders(owned[path], BOTH, "lite") for path in profile_files)
    assert not any(renders(owned[path], ["gcp"], None) for path in profile_files)


# The render beyond the golden.


def test_the_inventory_lists_the_files_that_only_a_render_holds(inventory: dict[str, Any]) -> None:
    """Since T094 the golden repo holds the other files of the render: the two that depend on the commit remain, and the budgets of a medium or large load (2026-12-09)."""
    listed = {entry["path"]: entry for entry in rendered_only_of(inventory)}
    assert set(listed) == {"celian.lock.yaml", ".copier-answers.yml", "k8s/overlays/prod/pdb.yaml"}
    assert listed["celian.lock.yaml"]["owner"] == "blueprint"
    assert listed[".copier-answers.yml"]["owner"] == "blueprint"


def test_the_golden_holds_the_files_that_a_render_writes_beyond_its_sources(files: list[str], inventory: dict[str, Any]) -> None:
    owners = {path: inventory["patterns"][index]["owner"] for path, index in classify(files, inventory).items()}
    assert owners["README.md"] == "project"
    assert owners["celian.spec.yaml"] == "project"
    assert owners["docs/blueprint.md"] == "blueprint"
    assert owners["docs/architecture.md"] == "blueprint"


def test_the_rendered_only_list_is_well_formed(files: list[str], inventory: dict[str, Any]) -> None:
    assert rendered_only_problems(files, inventory) == []


def test_the_golden_holds_the_short_readme_and_the_blueprint_page(files: list[str], inventory: dict[str, Any]) -> None:
    classes = classify(files, inventory)
    assert "rendered_as" not in inventory["patterns"][classes["README.md"]]
    assert inventory["patterns"][classes["README.md"]]["owner"] == "project"
    assert inventory["patterns"][classes["docs/blueprint.md"]]["owner"] == "blueprint"
    mapping = rendered_map(files, inventory)
    assert mapping["README.md"] == "project"
    assert mapping["docs/blueprint.md"] == "blueprint"


def test_the_standalone_copy_test_is_in_no_render(files: list[str], inventory: dict[str, Any]) -> None:
    """D7 of 2026-12-02: x01 left golden/saas-b2b, and no render holds a file of that name."""
    assert not [path for path in rendered_map(files, inventory) if "x01-standalone-copy" in path]


@pytest.mark.usefixtures("isolated_environment")
@pytest.mark.parametrize("spec", ["golden.yaml", "second-project.yaml", "local-lite.yaml", "gcp-only.yaml"])
def test_no_render_holds_the_standalone_copy_test(spec: str) -> None:
    built = tree(rendered(EXAMPLES / spec))
    assert not [path for path in built if "x01-standalone-copy" in path]


def test_the_expected_render_depends_on_the_targets(files: list[str], inventory: dict[str, Any]) -> None:
    full = expected_render(files, inventory, BOTH, "standard")
    only_gcp = expected_render(files, inventory, ["gcp"], None)
    assert "local/kind/cluster.yaml" in full
    assert "local/kind/cluster.yaml" not in only_gcp
    assert "gcp/envs/prod/variables.tf" in only_gcp
    assert full["docs/blueprint.md"] == "docs/blueprint.md"


def test_a_rendered_only_path_that_the_golden_also_renders_is_refused() -> None:
    broken = {
        "patterns": [_pattern(paths=["docs/blueprint.md"])],
        "rendered_only": [{"path": "docs/blueprint.md", "layer": "common", "owner": "blueprint", "why": "t", "required": True}],
    }
    assert any("docs/blueprint.md" in problem for problem in rendered_only_problems(["docs/blueprint.md"], broken))


def test_a_rendered_only_entry_needs_an_owner_and_a_reason() -> None:
    broken = {"patterns": [], "rendered_only": [{"path": "x", "layer": "common", "owner": "both", "required": True}]}
    problems = rendered_only_problems([], broken)
    assert any("owner" in problem for problem in problems)
    assert any("why" in problem for problem in problems)


# The skip list.


def test_the_skip_list_is_the_project_list_with_root_files_anchored(inventory: dict[str, Any]) -> None:
    patterns = skip_patterns(inventory)
    assert "/README.md" in patterns
    assert "/celian.spec.yaml" in patterns
    assert "src/**" in patterns
    assert ".github/CODEOWNERS" in patterns
    assert "security/scan-exceptions.yaml" in patterns
    assert "gcp/k8s/bootstrap/root-sync.yaml" not in patterns
    assert "/docs/blueprint.md" not in patterns
    assert len(patterns) == len(set(patterns))


def test_an_anchored_root_file_does_not_catch_a_namesake_deeper(inventory: dict[str, Any]) -> None:
    patterns = skip_patterns(inventory)
    assert skipped_paths(["README.md"], patterns) == {"README.md"}
    assert skipped_paths(["gcp/README.md", "docs/README.md"], patterns) == set()


def test_the_skip_list_catches_exactly_the_project_files(files: list[str], inventory: dict[str, Any]) -> None:
    mapping = rendered_map(files, inventory)
    projects = {path for path, owner in mapping.items() if owner == "project"}
    assert projects
    assert skipped_paths(sorted(mapping), skip_patterns(inventory)) == projects


def test_the_project_paths_are_the_paths_of_the_patterns_that_the_project_owns(
    inventory: dict[str, Any],
) -> None:
    paths = project_paths(inventory)
    assert "src/**" in paths and "README.md" in paths and "celian.spec.yaml" in paths
    assert "Taskfile.yml" not in paths
