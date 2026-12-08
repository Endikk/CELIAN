"""A render with one target holds no trace of the other (spec 002, T065; FR-012; SC-005; US-006; principle II).

A `local` render has no `gcp/` folder and no reference to the gcp layer: task,
README, workflow, composition of kustomize, CODEOWNERS. A `gcp` render, the
same for `local/`. A render with one target has no parity test. Two checks
carry it: no file that only the other target brings (the inventory says which),
and no text that names a path or a task of the other layer, by the same
expression as the `targets` variable of the inventory.

The checks pass on a blueprint that holds few files. They gain their force as
the porting of the golden repo (T068 to T072) and of the layers (steps 9 and
10) adds files.
"""

from __future__ import annotations

import re
from typing import Any

import pytest
from inventory_render import expected_render
from inventory_support import golden_files, load_inventory
from render import EXAMPLES, rendered, tree

pytestmark = pytest.mark.usefixtures("isolated_environment")

BOTH = ["local", "gcp"]
SHOWN = 25
CASES = {
    "local": (EXAMPLES / "local-lite.yaml", ["local"], "lite", "gcp"),
    "gcp": (EXAMPLES / "gcp-only.yaml", ["gcp"], None, "local"),
}


def _reference(layer: str) -> re.Pattern[str]:
    """A path or a task of the layer: `gcp/`, `gcp:`, a line that starts with `/gcp/`."""
    return re.compile(rf"(?m)(?<![\w./-]){layer}[/:]|^/{layer}/")


@pytest.fixture(scope="module")
def inventory() -> dict[str, Any]:
    return load_inventory()


@pytest.fixture(scope="module")
def files() -> list[str]:
    return golden_files()


@pytest.mark.parametrize("target", sorted(CASES))
def test_a_single_target_render_has_no_file_of_the_other_target(
    target: str, files: list[str], inventory: dict[str, Any]
) -> None:
    spec, targets, profile, other = CASES[target]
    built = set(tree(rendered(spec)))
    brought_by_other = set(expected_render(files, inventory, BOTH, "standard")) - set(
        expected_render(files, inventory, targets, profile)
    )
    leaked = sorted(built & brought_by_other)
    assert leaked == [], f"{len(leaked)} files of the {other} target, first: {leaked[:SHOWN]}"
    assert not [path for path in built if path.split("/", 1)[0] == other]


@pytest.mark.parametrize("target", sorted(CASES))
def test_a_single_target_render_names_nothing_of_the_other_layer(target: str) -> None:
    spec, _targets, _profile, other = CASES[target]
    pattern = _reference(other)
    found = [
        f"{path}: {match.group(0)!r}"
        for path, data in sorted(tree(rendered(spec)).items())
        if (match := pattern.search(data.decode("utf-8", errors="replace")))
    ]
    assert found == [], f"{len(found)} references, first: {found[:SHOWN]}"


@pytest.mark.parametrize("target", sorted(CASES))
def test_a_single_target_render_has_no_parity_test(target: str) -> None:
    spec = CASES[target][0]
    assert [path for path in tree(rendered(spec)) if "parity" in path] == []


def test_the_reference_expression_sees_a_path_and_a_task() -> None:
    gcp = _reference("gcp")
    assert gcp.search("run: task gcp:plan")
    assert gcp.search("path: gcp/envs/prod")
    assert gcp.search("/gcp/k8s/values/ @owner")
    assert not gcp.search("a word like wgcp/ or ../gcp/ or x.gcp/")
    assert not gcp.search("the gcp target")
