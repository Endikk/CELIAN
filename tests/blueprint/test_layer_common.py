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

`k8s/` in the renders of `both-lite.yaml` and `gcp-only.yaml` (spec 003, T007;
FR-003, FR-004; D25, H3). Config Sync applies `gcp/k8s/prod`, which includes
`k8s/overlays/prod` and so `k8s/base`: E16 proves them on the golden repo only.
Each `k8s/` file of these renders equals the golden file once the golden values
of its variables are replaced by those of the spec. The variable `targets` drops
the lines that name an absent layer, and in `k8s/` those lines are comments
(research R1, Q5): in a render without `local`, a file that carries `targets`
equals the golden file outside its comment lines, which no cluster reads.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml
from inventory_render import expected_render, rendered_only_of, rendered_path, renders
from inventory_support import GOLDEN_ROOT, REPO_ROOT, classify, golden_files, load_inventory, path_layer, patterns_of
from render import EXAMPLES, rendered, tree
from spec_values import golden_text_for, spec_values

pytestmark = pytest.mark.usefixtures("isolated_environment")

GOLDEN_SPEC = EXAMPLES / "golden.yaml"
BOTH = ["local", "gcp"]
WRITTEN_BY_COPIER_OR_CLI = {".copier-answers.yml", "celian.lock.yaml", "celian.spec.yaml"}
DIFFERENT_BY_DESIGN = {"docs/blueprint.md"}
SHOWN = 25
K8S = "k8s/"
K8S_CASES = {
    "both-lite": (EXAMPLES / "both-lite.yaml", BOTH, "lite"),
    "gcp-only": (EXAMPLES / "gcp-only.yaml", ["gcp"], None),
}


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


def test_no_file_of_the_render_is_optional_since_the_golden_is_regenerated(inventory: dict[str, Any]) -> None:
    optional = {entry["path"] for entry in rendered_only_of(inventory) if not entry["required"]}
    # The one exception: the budgets of a medium or large load, which the golden (small) does not hold (2026-12-09).
    assert optional == {"k8s/overlays/prod/pdb.yaml"}


def _k8s_expected(
    files: list[str], inventory: dict[str, Any], targets: list[str], profile: str | None
) -> dict[str, tuple[str, dict[str, Any]]]:
    """Rendered path to golden path and pattern, for the golden files of `k8s/` in a render of these targets."""
    patterns = patterns_of(inventory)
    return {
        rendered_path(path, patterns[index]): (path, patterns[index])
        for path, index in classify(files, inventory).items()
        if index is not None
        and path.startswith(K8S)
        and patterns[index].get("owner") != "celian"
        and renders(patterns[index], targets, profile)
    }


def _rendered_k8s(spec: Path) -> dict[str, bytes]:
    return {path: data for path, data in tree(rendered(spec)).items() if path.startswith(K8S)}


def _without_comment_lines(data: bytes) -> bytes:
    return b"".join(line for line in data.splitlines(keepends=True) if not line.lstrip().startswith(b"#"))


def same_k8s_file(built: bytes, expected: bytes, pattern: dict[str, Any], targets: list[str]) -> bool:
    """Equal bytes, or, when `targets` dropped the lines of an absent layer, equal bytes outside the comment lines."""
    if built == expected:
        return True
    drops_lines = "targets" in pattern.get("variables", []) and set(targets) != set(BOTH)
    return drops_lines and _without_comment_lines(built) == _without_comment_lines(expected)


def test_a_k8s_file_may_lose_a_comment_line_only_when_targets_drops_it() -> None:
    golden = b"# names local/scripts/app.sh\nkind: Namespace\n"
    built = b"kind: Namespace\n"
    carries_targets = {"variables": ["project_name", "targets"]}
    assert same_k8s_file(built, golden, carries_targets, ["gcp"])
    assert not same_k8s_file(built, golden, carries_targets, BOTH)
    assert not same_k8s_file(built, golden, {"variables": ["project_name"]}, ["gcp"])


def test_a_k8s_file_that_changes_a_value_differs_even_when_targets_drops_lines() -> None:
    carries_targets = {"variables": ["project_name", "targets"]}
    assert not same_k8s_file(b"kind: Namespace\n", b"kind: Service\n", carries_targets, ["gcp"])


@pytest.mark.parametrize("case", sorted(K8S_CASES))
def test_the_render_holds_every_k8s_file_of_the_golden(case: str, files: list[str], inventory: dict[str, Any]) -> None:
    spec, targets, profile = K8S_CASES[case]
    missing = sorted(set(_k8s_expected(files, inventory, targets, profile)) - set(_rendered_k8s(spec)))
    assert missing == [], f"{len(missing)} missing, first: {missing[:SHOWN]}"


@pytest.mark.parametrize("case", sorted(K8S_CASES))
def test_the_render_holds_no_k8s_file_that_the_inventory_does_not_know(
    case: str, files: list[str], inventory: dict[str, Any]
) -> None:
    spec, targets, profile = K8S_CASES[case]
    known = set(_k8s_expected(files, inventory, targets, profile)) | {
        entry["path"] for entry in rendered_only_of(inventory) if entry["path"].startswith(K8S)
    }
    extra = sorted(set(_rendered_k8s(spec)) - known)
    assert extra == [], f"{len(extra)} unknown, first: {extra[:SHOWN]}"


@pytest.mark.parametrize("case", sorted(K8S_CASES))
def test_each_k8s_file_equals_the_golden_file_with_the_values_of_the_spec(
    case: str, files: list[str], inventory: dict[str, Any]
) -> None:
    spec, targets, profile = K8S_CASES[case]
    built = _rendered_k8s(spec)
    values = spec_values(yaml.safe_load(spec.read_text(encoding="utf-8")))
    different = [
        path
        for path, (golden, pattern) in sorted(_k8s_expected(files, inventory, targets, profile).items())
        if path in built
        and not same_k8s_file(built[path], golden_text_for(golden, pattern, values, inventory), pattern, targets)
    ]
    assert different == [], f"{len(different)} differ, first: {different[:SHOWN]}"
