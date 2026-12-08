"""The inventory of the golden repo covers every file (spec 002, step 6, T050).

Part 1 runs each rule on the real inventory and the real golden repo. Part 2
runs each rule on a small broken inventory, so that a rule that stops failing
is noticed. Traceability: FR-012, FR-013; RS-02, RS-05.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

import pytest
from inventory_support import (
    GOLDEN_ROOT,
    REPO_ROOT,
    classify,
    coverage_problems,
    dead_pattern_problems,
    digest_problems,
    glob_regex,
    golden_files,
    golden_reader,
    layer_problems,
    load_inventory,
    path_layer,
    raw_problems,
    reserved_path_problems,
    shape_problems,
    shared_value_problems,
    template_problems,
    value_problems,
)

DIGEST = "@sha256:" + "a" * 64

Reader = Callable[[str], str]


@pytest.fixture(scope="module")
def inventory() -> dict[str, Any]:
    return load_inventory()


@pytest.fixture(scope="module")
def files() -> list[str]:
    return golden_files()


@pytest.fixture(scope="module")
def read() -> Reader:
    return golden_reader()


def _none(problems: list[str]) -> None:
    assert problems == [], "\n".join(problems[:40]) + f"\n({len(problems)} in all)"


# Part 1: the real inventory.


def test_the_golden_repo_has_files(files: list[str]) -> None:
    assert len(files) > 100


def test_inventory_has_the_expected_shape(inventory: dict[str, Any]) -> None:
    _none(shape_problems(inventory))


def test_inventory_covers_every_golden_file(files: list[str], inventory: dict[str, Any]) -> None:
    _none(coverage_problems(files, inventory))


def test_no_pattern_is_dead(files: list[str], inventory: dict[str, Any]) -> None:
    _none(dead_pattern_problems(files, inventory))


def test_layer_follows_the_path_rule(files: list[str], inventory: dict[str, Any]) -> None:
    _none(layer_problems(files, inventory))


def test_templates_name_variables_and_variables_are_declared(inventory: dict[str, Any]) -> None:
    _none(template_problems(inventory))


def test_scanned_values_and_templates_agree(
    files: list[str], inventory: dict[str, Any], read: Reader
) -> None:
    _none(value_problems(files, inventory, read))


def test_templates_with_syntax_of_their_own_are_raw(
    files: list[str], inventory: dict[str, Any], read: Reader
) -> None:
    _none(raw_problems(files, inventory, read))


def test_no_file_cumulates_a_digest_and_a_variable_without_extraction(
    files: list[str], inventory: dict[str, Any], read: Reader
) -> None:
    _none(digest_problems(files, inventory, read))


def test_shared_values_are_constants_in_their_files(
    files: list[str], inventory: dict[str, Any], read: Reader
) -> None:
    _none(shared_value_problems(files, inventory, read))


def test_files_reserved_by_codeowners_belong_to_the_project(
    files: list[str], inventory: dict[str, Any], read: Reader
) -> None:
    _none(reserved_path_problems(files, inventory, read(".github/CODEOWNERS")))


# Files that hold decisions of the project, not of the blueprint. A copier
# update that rewrote them would drop a security exception that the user wrote
# (ARCHI review of T054, points 1 and 3). root-sync.yaml left this list on
# 2026-12-02: the repository is mandatory under gcp (D1), so the blueprint
# renders the file entirely from the spec.
PROJECT_DECISIONS = ("security/scan-exceptions.yaml",)


def test_files_that_hold_decisions_of_the_project_belong_to_the_project(
    files: list[str], inventory: dict[str, Any]
) -> None:
    owners = {path: inventory["patterns"][index]["owner"] for path, index in classify(files, inventory).items()}
    wrong = [f"{path}: owner is {owners[path]}" for path in PROJECT_DECISIONS if owners[path] != "project"]
    _none(wrong)


X01_IN_GOLDEN = "tests/export/x01-standalone-copy.sh"
X01_IN_CELIAN = "tests/golden/x01-standalone-copy.sh"


def test_the_test_that_copies_the_golden_out_of_celian_lives_outside_the_golden(
    files: list[str], inventory: dict[str, Any]
) -> None:
    """D7 of 2026-12-02: x01 is a file of CELIAN at the root, not a file of golden/saas-b2b."""
    assert X01_IN_GOLDEN not in files
    assert not [name for name in files if name.endswith("x01-standalone-copy.sh")]
    assert (REPO_ROOT / X01_IN_CELIAN).is_file()
    assert not (REPO_ROOT / GOLDEN_ROOT / X01_IN_GOLDEN).exists()
    listed = [glob for pattern in inventory["patterns"] for glob in pattern["paths"]]
    assert X01_IN_GOLDEN not in listed, "the inventory lists the golden repo only"
    assert not [glob for glob in listed if "x01" in glob]


# Part 2: each rule fails on a broken inventory.


def test_a_path_reserved_by_codeowners_must_be_project_owned() -> None:
    codeowners = "* @a\n# comment\n/gcp/values/ @a  # trailing\n"
    broken = _inventory(_pattern(paths=["gcp/values/**"]), _pattern(paths=["**"]))
    assert len(reserved_path_problems(["gcp/values/x.yaml", "other.txt"], broken, codeowners)) == 1
    fixed = _inventory(_pattern(paths=["gcp/values/**"], owner="project"), _pattern(paths=["**"]))
    assert reserved_path_problems(["gcp/values/x.yaml", "other.txt"], fixed, codeowners) == []


def test_the_celian_owner_renders_nothing() -> None:
    kept = _inventory(_pattern(owner="celian"))
    assert shape_problems(kept) == []
    rendered = _inventory(_pattern(owner="celian", template=True, variables=["project_name"]))
    assert any("celian" in p for p in shape_problems(rendered))
    text = {"x.sh": "saas-b2b"}
    scanned = _inventory(_pattern(owner="celian"), variables={"project_name": NAME})
    assert value_problems(["x.sh"], scanned, text.__getitem__) == []


def _pattern(**changes: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "paths": ["**"],
        "layer": "common",
        "owner": "blueprint",
        "template": False,
        "why": "test",
    }
    base.update(changes)
    return base


def _inventory(*patterns: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {
        "version": 1,
        "source": "golden/saas-b2b",
        "variables": extra.pop("variables", {}),
        "patterns": list(patterns),
        **extra,
    }


NAME = {"origin": "spec", "golden_value": "saas-b2b", "scan": "saas-b2b", "why": "test"}


def test_glob_forms() -> None:
    assert glob_regex("src/**").match("src/Api/Program.cs")
    assert glob_regex("**/*.tf").match("gcp/envs/prod/a.tf")
    assert glob_regex("**/*.tf").match("a.tf")
    assert glob_regex("*.md").match("README.md")
    assert not glob_regex("*.md").match("docs/README.md")
    assert not glob_regex("src").match("src/a")


def test_layer_of_a_path() -> None:
    assert path_layer("local/kind/cluster.yaml") == "local"
    assert path_layer("gcp/envs/prod/a.tf") == "gcp"
    assert path_layer("k8s/overlays/local/kustomization.yaml") == "common"
    assert path_layer("Taskfile.yml") == "common"


def test_an_uncovered_file_is_reported() -> None:
    broken = _inventory(_pattern(paths=["src/**"]))
    assert coverage_problems(["src/a", "README.md"], broken) == ["no pattern covers README.md"]


def test_a_dead_pattern_is_reported() -> None:
    broken = _inventory(_pattern(paths=["**"]), _pattern(paths=["src/**"]))
    assert len(dead_pattern_problems(["src/a"], broken)) == 1


def test_first_match_wins() -> None:
    first = _inventory(_pattern(paths=["src/**"], owner="project"), _pattern(paths=["**"]))
    assert dead_pattern_problems(["src/a", "b"], first) == []


def test_a_wrong_layer_is_reported() -> None:
    broken = _inventory(_pattern(paths=["local/**"], layer="common"))
    assert len(layer_problems(["local/a"], broken)) == 1


def test_an_owner_other_than_project_or_blueprint_is_refused() -> None:
    broken = _inventory(_pattern(owner="both"))
    assert any("owner" in problem for problem in shape_problems(broken))


def test_a_template_without_variable_is_reported() -> None:
    broken = _inventory(_pattern(template=True, variables=[]))
    assert any("names no variable" in problem for problem in template_problems(broken))


def test_a_variable_on_a_plain_file_is_reported() -> None:
    broken = _inventory(_pattern(variables=["project_name"]), variables={"project_name": NAME})
    assert any("not a template" in problem for problem in template_problems(broken))


def test_an_undeclared_and_an_unused_variable_are_reported() -> None:
    undeclared = _inventory(_pattern(template=True, variables=["x"]))
    assert any("not declared" in problem for problem in template_problems(undeclared))
    unused = _inventory(_pattern(), variables={"project_name": NAME})
    assert any("no pattern uses it" in problem for problem in template_problems(unused))


def test_a_file_with_the_value_must_be_a_template_or_justified() -> None:
    text = {"a.yaml": "name: saas-b2b"}
    plain = _inventory(_pattern(), variables={"project_name": NAME})
    assert len(value_problems(["a.yaml"], plain, text.__getitem__)) == 1
    templated = _inventory(
        _pattern(template=True, variables=["project_name"]), variables={"project_name": NAME}
    )
    assert value_problems(["a.yaml"], templated, text.__getitem__) == []
    kept = _inventory(_pattern(literal="the kind of project"), variables={"project_name": NAME})
    assert value_problems(["a.yaml"], kept, text.__getitem__) == []
    neutral = _inventory(_pattern(neutralize="use a neutral name"), variables={"project_name": NAME})
    assert value_problems(["a.yaml"], neutral, text.__getitem__) == []


def test_a_template_without_the_value_is_reported() -> None:
    text = {"a.yaml": "name: other"}
    broken = _inventory(
        _pattern(template=True, variables=["project_name"]), variables={"project_name": NAME}
    )
    problems = value_problems(["a.yaml"], broken, text.__getitem__)
    assert any("holds no value" in problem for problem in problems)


def test_the_common_always_scope_leaves_conditional_files_alone() -> None:
    targets = {
        "origin": "spec",
        "golden_value": "x",
        "scan": "gcp/",
        "scan_scope": "common-always",
        "why": "t",
    }
    text = {"a.yml": "run gcp/envs/prod"}
    always = _inventory(_pattern(), variables={"targets": targets})
    assert len(value_problems(["a.yml"], always, text.__getitem__)) == 1
    conditional = _inventory(_pattern(when_targets=["gcp"]), variables={"targets": targets})
    assert value_problems(["a.yml"], conditional, text.__getitem__) == []
    in_layer = _inventory(_pattern(layer="gcp"), variables={"targets": targets})
    assert value_problems(["a.yml"], in_layer, text.__getitem__) == []


def test_foreign_jinja_syntax_needs_raw() -> None:
    text = {"a.yml": "run: ${{ github.sha }} saas-b2b"}
    broken = _inventory(
        _pattern(template=True, variables=["project_name"]), variables={"project_name": NAME}
    )
    assert any("must be marked raw" in p for p in raw_problems(["a.yml"], broken, text.__getitem__))
    fixed = _inventory(
        _pattern(template=True, variables=["project_name"], raw=True),
        variables={"project_name": NAME},
    )
    assert raw_problems(["a.yml"], fixed, text.__getitem__) == []
    claim = _inventory(_pattern(template=True, variables=["project_name"], raw=True))
    problems = raw_problems(["b.yml"], claim, {"b.yml": "x"}.__getitem__)
    assert any("holds no Jinja" in p for p in problems)


def test_a_digest_and_a_variable_need_an_extraction() -> None:
    text = {"a.yaml": f"image: x{DIGEST} saas-b2b"}
    broken = _inventory(
        _pattern(template=True, variables=["project_name"]), variables={"project_name": NAME}
    )
    assert len(digest_problems(["a.yaml"], broken, text.__getitem__)) == 1
    fixed = _inventory(
        _pattern(
            template=True,
            variables=["project_name"],
            digest_extraction="move the digest to a plain file",
        ),
        variables={"project_name": NAME},
    )
    assert digest_problems(["a.yaml"], fixed, text.__getitem__) == []
    plain = _inventory(_pattern())
    assert digest_problems(["a.yaml"], plain, text.__getitem__) == []


def test_a_shared_value_in_a_template_is_reported() -> None:
    shared = {
        "postgres_major": {
            "value": "18",
            "needle": "postgres:18",
            "files": ["a.yaml"],
            "decision": "constant",
            "why": "the image digest is bound to the version",
        }
    }
    text = {"a.yaml": "image: postgres:18"}
    templated = _inventory(
        _pattern(template=True, variables=["project_name"]),
        variables={"project_name": NAME},
        shared_values=shared,
    )
    problems = shared_value_problems(["a.yaml"], templated, text.__getitem__)
    assert any("is a template" in p for p in problems)
    plain = _inventory(_pattern(), shared_values=shared)
    assert shared_value_problems(["a.yaml"], plain, text.__getitem__) == []
    problems = shared_value_problems(["a.yaml"], plain, {"a.yaml": "x"}.__getitem__)
    assert any("does not hold" in p for p in problems)


def test_shape_refuses_unknown_keys_and_a_literal_with_a_neutralize() -> None:
    broken = _inventory(_pattern(template=True, variables=["v"], literal="x", neutralize="y", surprise=1))
    problems = shape_problems(broken)
    assert any("unknown keys" in p for p in problems)
    assert any("exclude each other" in p for p in problems)
    assert shape_problems(copy.deepcopy(_inventory(_pattern()))) == []


def test_a_template_may_keep_a_value_it_does_not_name() -> None:
    pid = {"origin": "spec", "golden_value": "PROJECT_ID", "scan": "PROJECT_ID", "why": "t"}
    text = {"a.rego": "saas-b2b PROJECT_ID"}
    kept = _inventory(
        _pattern(template=True, variables=["project_name"], literal="PROJECT_ID is a placeholder the policy accepts"),
        variables={"project_name": NAME, "gcp_project_id": pid},
    )
    problems = value_problems(["a.rego"], kept, text.__getitem__)
    assert not any("gcp_project_id" in p for p in problems if "holds a value" in p)
    bare = _inventory(
        _pattern(template=True, variables=["project_name"]),
        variables={"project_name": NAME, "gcp_project_id": pid},
    )
    assert len(value_problems(["a.rego"], bare, text.__getitem__)) == 1


def test_the_repository_makes_root_sync_a_file_of_the_blueprint(
    files: list[str], inventory: dict[str, Any]
) -> None:
    """D1 of 2026-12-02: project.repository is required under gcp, root-sync.yaml is rendered from the spec."""
    path = "gcp/k8s/bootstrap/root-sync.yaml"
    pattern = inventory["patterns"][classify(files, inventory)[path]]
    assert pattern["owner"] == "blueprint"
    assert "repository" in pattern["variables"]
