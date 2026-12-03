"""The gcp layer of the blueprint renders the golden repo (spec 002, T079; FR-009, FR-012, FR-006; SC-004; US-006).

Two specs are rendered by `celian.generate`: `gcp-only.yaml` (the case of the
task) and `golden.yaml` (both targets, so that the layer is also proven next to
`local`). In each render, `gcp/` holds the files that the inventory expects and
no other, plus the rendered-only files of the layer. A file that is not a
template equals the golden file byte for byte. A template equals the golden
file once the golden values of its variables are replaced by those of the
spec, with the expression that the inventory gives for each variable (the golden
holds `saas-b2b`, `PROJECT_ID`, `<REGION>`, `OWNER/REPO`).

D12 of the DSI (2026-12-02): the blueprint writes `gcp/tofu/terraform.tfvars.example`,
a template with `name` and `app_namespace` equal to the name of the project, so
that the access of the application to its secrets does not break without a
message. The OpenTofu label `owner` stays the user's. The file is not in the
golden repo: the inventory lists it under `rendered_only`.

The hosting test (FR-006): the spec names no service. The catalog gives the
managed option of each declared brick, `celian.lock.yaml` records it, and the
OpenTofu root holds the resource that serves it.

The tests fail while the blueprint holds no `gcp/` folder: the porting of
`gcp/` (T080, T081) turns them green (T082).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from celian.catalog import load_catalog
from inventory_render import rendered_only_of, renders
from inventory_support import (
    GOLDEN_ROOT,
    REPO_ROOT,
    classify,
    golden_files,
    load_inventory,
    path_layer,
    patterns_of,
    variables_of,
)
from render import CATALOG, EXAMPLES, rendered, tree

pytestmark = pytest.mark.usefixtures("isolated_environment")

GCP_ONLY = EXAMPLES / "gcp-only.yaml"
GOLDEN = EXAMPLES / "golden.yaml"
CASES = {
    "gcp-only": (GCP_ONLY, ["gcp"], None),
    "golden": (GOLDEN, ["local", "gcp"], "standard"),
}
NOT_GCP = (EXAMPLES / "local-lite.yaml", EXAMPLES / "local-standard.yaml")
TFVARS_EXAMPLE = "gcp/tofu/terraform.tfvars.example"
TFVARS_KEYS = {"name", "app_namespace"}
TFVARS_LINE = re.compile(r'^(?P<key>[a-z_]+)\s*=\s*"(?P<value>[^"]*)"\s*$')
# A file that a root loads without being asked (the policy fixtures under gcp/policy/ are not roots).
OPENTOFU_ROOT_TFVARS = re.compile(r"gcp/(tofu|bootstrap|budget)/[^/]*\.tfvars(\.json)?")
SHOWN = 25
# What serves each declared brick in the OpenTofu root of the golden repo.
RESOURCE_OF = {
    "database": "google_sql_database_instance",
    "cache": "google_memorystore_instance",
    "secrets": "google_secret_manager_secret",
    "gateway": "gateway_api_config",
}


@pytest.fixture(scope="module")
def inventory() -> dict[str, Any]:
    return load_inventory()


@pytest.fixture(scope="module")
def files() -> list[str]:
    return golden_files()


def _spec(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _values(spec: dict[str, Any]) -> dict[str, str]:
    """The value that each variable of the inventory takes in a render of this spec."""
    project = spec["project"]
    return {
        "project_name": project["name"],
        "owners": " ".join(project["owners"]),
        "gcp_project_id": spec["gcp"]["project_id"],
        "gcp_region": spec["gcp"]["region"],
        "repository": project["repository"],
    }


def _gcp(paths: Any) -> set[str]:
    return {path for path in paths if path_layer(path) == "gcp"}


def _rendered_gcp(spec: Path) -> dict[str, bytes]:
    return {path: data for path, data in tree(rendered(spec)).items() if path_layer(path) == "gcp"}


def _expected(
    files: list[str], inventory: dict[str, Any], targets: list[str], profile: str | None
) -> dict[str, tuple[str, dict[str, Any]]]:
    """Rendered path to golden path and pattern, for the golden files of the gcp layer in this render."""
    patterns = patterns_of(inventory)
    return {
        path: (path, patterns[index])
        for path, index in classify(files, inventory).items()
        if index is not None
        and path_layer(path) == "gcp"
        and patterns[index].get("owner") != "celian"
        and renders(patterns[index], targets, profile)
    }


def _golden_text_for(golden: str, pattern: dict[str, Any], values: dict[str, str], inventory: dict[str, Any]) -> bytes:
    """The golden file, with the golden value of each variable of the pattern replaced by the spec's."""
    data = (REPO_ROOT / GOLDEN_ROOT / golden).read_bytes()
    if not pattern.get("template"):
        return data
    text = data.decode("utf-8")
    variables = variables_of(inventory)
    for name in pattern.get("variables", []):
        if name not in values:
            continue
        replacement = values[name]
        text = re.sub(variables[name]["scan"], lambda _match, value=replacement: value, text)
    return text.encode("utf-8")


@pytest.mark.parametrize("case", sorted(CASES))
def test_the_render_holds_every_gcp_file_of_the_golden(case: str, files: list[str], inventory: dict[str, Any]) -> None:
    spec, targets, profile = CASES[case]
    missing = sorted(set(_expected(files, inventory, targets, profile)) - set(_rendered_gcp(spec)))
    assert missing == [], f"{len(missing)} missing, first: {missing[:SHOWN]}"


@pytest.mark.parametrize("case", sorted(CASES))
def test_the_render_holds_no_gcp_file_that_the_inventory_does_not_know(
    case: str, files: list[str], inventory: dict[str, Any]
) -> None:
    spec, targets, profile = CASES[case]
    known = set(_expected(files, inventory, targets, profile)) | _gcp(
        entry["path"] for entry in rendered_only_of(inventory)
    )
    known.add(TFVARS_EXAMPLE)
    extra = sorted(set(_rendered_gcp(spec)) - known)
    assert extra == [], f"{len(extra)} unknown, first: {extra[:SHOWN]}"


@pytest.mark.parametrize("case", sorted(CASES))
def test_each_gcp_file_equals_the_golden_file(case: str, files: list[str], inventory: dict[str, Any]) -> None:
    spec, targets, profile = CASES[case]
    built = _rendered_gcp(spec)
    values = _values(_spec(spec))
    different = [
        path
        for path, (golden, pattern) in sorted(_expected(files, inventory, targets, profile).items())
        if path in built and built[path] != _golden_text_for(golden, pattern, values, inventory)
    ]
    assert different == [], f"{len(different)} differ, first: {different[:SHOWN]}"


@pytest.mark.parametrize("spec", NOT_GCP, ids=lambda path: path.stem)
def test_the_gcp_folder_is_absent_when_gcp_is_not_targeted(spec: Path) -> None:
    assert _gcp(tree(rendered(spec))) == set()


def test_the_inventory_lists_the_tfvars_example_as_a_golden_file(inventory: dict[str, Any]) -> None:
    """D12, T094: the golden repo holds the file since its regeneration, so it is a pattern and no longer rendered_only."""
    owned = [pattern for pattern in inventory["patterns"] if TFVARS_EXAMPLE in pattern["paths"]]
    assert len(owned) == 1, f"{TFVARS_EXAMPLE} is in {len(owned)} patterns"
    assert owned[0]["layer"] == "gcp"
    assert owned[0]["owner"] == "blueprint"
    assert TFVARS_EXAMPLE not in {entry["path"] for entry in rendered_only_of(inventory)}


@pytest.mark.parametrize("case", sorted(CASES))
def test_the_tfvars_example_gives_the_name_to_name_and_app_namespace(case: str) -> None:
    """D12: both values equal the name of the project; `owner` and the other inputs stay the user's."""
    spec, _targets, _profile = CASES[case]
    built = _rendered_gcp(spec)
    assert TFVARS_EXAMPLE in built, f"{TFVARS_EXAMPLE} is not rendered"
    assigned: dict[str, str] = {}
    for line in built[TFVARS_EXAMPLE].decode("utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = TFVARS_LINE.match(stripped)
        assert match, f"not a plain string assignment: {line!r}"
        assert match["key"] not in assigned, f"{match['key']} is assigned twice"
        assigned[match["key"]] = match["value"]
    name = _spec(spec)["project"]["name"]
    assert assigned == {key: name for key in TFVARS_KEYS}


@pytest.mark.parametrize("case", sorted(CASES))
def test_no_tfvars_file_that_opentofu_reads_by_itself_is_rendered(case: str) -> None:
    """S15 refuses a tfvars file that sets a protection, and OpenTofu loads `terraform.tfvars` unasked."""
    spec, _targets, _profile = CASES[case]
    names = [path for path in tree(rendered(spec)) if OPENTOFU_ROOT_TFVARS.fullmatch(path)]
    assert names == [], f"tfvars files that OpenTofu reads: {names}"


def test_the_hosting_mode_of_each_brick_picks_the_managed_option_of_the_catalog() -> None:
    """FR-006: no service name in the spec, the catalog names it, the lock records it, the root serves it."""
    spec_text = GCP_ONLY.read_text(encoding="utf-8")
    spec = yaml.safe_load(spec_text)
    catalog = load_catalog(CATALOG)
    every_service = {
        option.service
        for entry in catalog.entries.values()
        for option in entry.gcp
        if option.service
    }
    named = sorted(service for service in every_service if service.lower() in spec_text.lower())
    assert named == [], f"the spec names services: {named}"

    built = tree(rendered(GCP_ONLY))
    lock = yaml.safe_load(built["celian.lock.yaml"])
    on_gcp = {item["brick"]: item for item in lock["bricks"] if item["target"] == "gcp"}
    tofu = "\n".join(
        data.decode("utf-8") for path, data in sorted(built.items()) if re.fullmatch(r"gcp/tofu/[^/]+\.tf", path)
    )
    for brick in sorted(spec["components"]):
        entry = catalog.get(brick)
        assert entry is not None, f"{brick}: no catalog entry"
        managed = [option for option in entry.gcp if option.kind == "managed"]
        assert len(managed) == 1, f"{brick}: {len(managed)} managed options in the catalog"
        assert spec["hosting"][brick]["mode"] == "managed"
        assert on_gcp[brick]["mode"] == "managed"
        assert on_gcp[brick]["service"] == managed[0].service
        assert RESOURCE_OF[brick] in tofu, f"{brick}: gcp/tofu holds no {RESOURCE_OF[brick]}"


VAR_FILE_OF_README = re.compile(r"-var-file=(?P<name>[A-Za-z0-9_.-]+)")
TFVARS_README = "gcp/README.md"


@pytest.mark.parametrize("case", sorted(CASES))
def test_the_tfvars_example_tells_to_copy_it_under_the_name_of_the_readme(case: str) -> None:
    """The README says `plan.tfvars`, outside the repository; the example says the same, never `terraform.tfvars`."""
    spec, _targets, _profile = CASES[case]
    built = _rendered_gcp(spec)
    readme = built[TFVARS_README].decode("utf-8")
    names = {match["name"] for match in VAR_FILE_OF_README.finditer(readme)}
    assert len(names) == 1, f"the README of gcp/ gives {names} as the variable file"
    (name,) = names
    comments = [
        line
        for line in built[TFVARS_EXAMPLE].decode("utf-8").splitlines()
        if line.strip().startswith("#")
    ]
    text = "\n".join(comments)
    assert name in text, f"the example does not name {name}"
    assert "outside the repository" in text, "the example does not say to keep the copy out of the repository"
    assert "terraform.tfvars" not in text.replace("terraform.tfvars.example", ""), (
        "the example tells to copy to terraform.tfvars, which OpenTofu loads unasked"
    )
