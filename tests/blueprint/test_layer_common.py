"""The common layer of the blueprint renders the golden repo (spec 002, T063; FR-009, FR-015; SC-004).

`golden.yaml` is rendered by `celian.generate`. Outside `local/` and `gcp/`,
the render is the same tree as the golden repo, compared byte for byte. What
differs by design (D5 of the DSI, 2026-12-02): the golden README becomes
`docs/blueprint.md`, a short `README.md` of the project takes its place, and
three files come from Copier or from the CLI, not from the golden repo
(`.copier-answers.yml`, `celian.lock.yaml`, `celian.spec.yaml`). They are not
compared; the inventory lists them under `rendered_only`.

The tests fail while the blueprint holds fewer files than the golden repo:
the porting of `src/`, `k8s/`, `policy/`, `security/`, `tests/` and of the root
files (T068 to T072) turns them green (T073).
"""

from __future__ import annotations

from typing import Any

import pytest
import yaml
from inventory_render import expected_render, rendered_only_of
from inventory_support import GOLDEN_ROOT, REPO_ROOT, golden_files, load_inventory, path_layer
from render import EXAMPLES, rendered, tree

pytestmark = pytest.mark.usefixtures("isolated_environment")

GOLDEN_SPEC = EXAMPLES / "golden.yaml"
BOTH = ["local", "gcp"]
WRITTEN_BY_COPIER_OR_CLI = {".copier-answers.yml", "celian.lock.yaml", "celian.spec.yaml"}
DIFFERENT_BY_DESIGN = {"docs/blueprint.md"}
SHOWN = 25


def _common(paths: Any) -> set[str]:
    return {path for path in paths if path_layer(path) == "common"}


@pytest.fixture(scope="module")
def inventory() -> dict[str, Any]:
    return load_inventory()


@pytest.fixture(scope="module")
def files() -> list[str]:
    return golden_files()


def _render() -> dict[str, bytes]:
    return tree(rendered(GOLDEN_SPEC))


def _expected(files: list[str], inventory: dict[str, Any]) -> dict[str, str]:
    expected = expected_render(files, inventory, BOTH, "standard")
    return {path: source for path, source in expected.items() if path_layer(path) == "common"}


def test_the_render_holds_every_common_file_of_the_golden(files: list[str], inventory: dict[str, Any]) -> None:
    missing = sorted(set(_expected(files, inventory)) - _common(_render()))
    assert missing == [], f"{len(missing)} missing, first: {missing[:SHOWN]}"


def test_the_render_holds_no_common_file_that_the_inventory_does_not_know(
    files: list[str], inventory: dict[str, Any]
) -> None:
    known = set(_expected(files, inventory)) | {entry["path"] for entry in rendered_only_of(inventory)}
    extra = sorted(_common(_render()) - known)
    assert extra == [], f"{len(extra)} unknown, first: {extra[:SHOWN]}"


def test_each_common_file_equals_the_golden_file(files: list[str], inventory: dict[str, Any]) -> None:
    built = _render()
    different = [
        path
        for path, source in sorted(_expected(files, inventory).items())
        if path not in DIFFERENT_BY_DESIGN
        and path in built
        and built[path] != (REPO_ROOT / GOLDEN_ROOT / source).read_bytes()
    ]
    assert different == [], f"{len(different)} differ, first: {different[:SHOWN]}"


def test_the_readme_is_short_and_points_to_the_blueprint_page() -> None:
    built = _render()
    assert "README.md" in built and "docs/blueprint.md" in built
    readme = built["README.md"].decode("utf-8")
    assert "docs/blueprint.md" in readme
    assert len(readme.splitlines()) < len(built["docs/blueprint.md"].decode("utf-8").splitlines())


def test_the_blueprint_page_says_what_the_references_name() -> None:
    """D6: the references to ADR, specs and RS keep their text, and one line says whose documents they are."""
    page = _render()["docs/blueprint.md"].decode("utf-8")
    assert "https://github.com/Endikk/CELIAN" in page


def test_the_answers_file_is_written_with_its_keys() -> None:
    """ADR-020: not versioned in the golden repo, written by the template of the same name."""
    answers = yaml.safe_load(_render()[".copier-answers.yml"])
    assert {"_commit", "_src_path", "project_name", "targets"} <= set(answers)
    assert answers["project_name"] == "saas-b2b"


def test_the_render_writes_the_spec_and_the_lock() -> None:
    built = _render()
    assert built["celian.spec.yaml"] == GOLDEN_SPEC.read_bytes()
    assert "blueprint_sha" in yaml.safe_load(built["celian.lock.yaml"])


def test_the_files_that_a_later_step_writes_are_not_required(inventory: dict[str, Any]) -> None:
    optional = {entry["path"] for entry in rendered_only_of(inventory) if not entry["required"]}
    assert optional == {"docs/architecture.md"}
