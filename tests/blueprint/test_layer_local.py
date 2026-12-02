"""The `local` layer of the blueprint renders the golden repo (spec 002, T074; FR-009, FR-012; SC-004; US-005).

Three things are checked on renders of the examples of `schema/examples/valid`.

1. `local-standard.yaml`, restricted to `local/`, is the tree of
   `golden/saas-b2b/local/`, byte for byte. The example names its project
   `demo-standard`, the golden repo is `saas-b2b` with the owner `@Endikk`: the
   test renders a copy of the example with those two values (the same two that
   `golden.yaml` carries), so that a file with a project value can be equal.
2. `local-lite.yaml` carries no Flux, no Keycloak and no Mailpit: no file of
   the standard profile, no manifest that composes or names them, and a vendor
   checksum file that lists no file the render does not hold.
3. `local/` is absent when `local` is not a target.

The tests fail while the blueprint holds no `local/` folder: the ports of
T075 to T077 turn them green (T078).
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath
from typing import Any

import pytest
import yaml
from inventory_render import expected_render
from inventory_support import GOLDEN_ROOT, REPO_ROOT, golden_files, load_inventory, path_layer
from render import EXAMPLES, rendered, tree

pytestmark = pytest.mark.usefixtures("isolated_environment")

SHOWN = 25
GOLDEN_NAME = "saas-b2b"
GOLDEN_OWNER = '"@Endikk"'
SUMS = "local/vendor/SHA256SUMS"
FLUX_VENDOR = "local/vendor/flux/"
COMPOSED = ("resources", "components", "bases")
FLUX_API = re.compile(r"fluxcd\.io")
STANDARD_IMAGE = re.compile(r"(?m)^\s*-?\s*image:\s*\S*(keycloak|mailpit)", re.IGNORECASE)
NOT_A_MANIFEST_OF_THE_PROFILE = ("local/vendor/", "local/tests/", "local/policy/")


@pytest.fixture(scope="module")
def inventory() -> dict[str, Any]:
    return load_inventory()


@pytest.fixture(scope="module")
def files() -> list[str]:
    return golden_files()


@pytest.fixture(scope="module")
def golden_spec(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """`local-standard.yaml` with the project name and the owner of the golden repo."""
    text = (EXAMPLES / "local-standard.yaml").read_text(encoding="utf-8")
    named = text.replace("name: demo-standard", f"name: {GOLDEN_NAME}")
    owned = re.sub(r"(?m)^(\s*owners:).*$", rf"\1 [{GOLDEN_OWNER}]", named)
    assert named != text and owned != named, "local-standard.yaml changed: update the two replacements"
    path = tmp_path_factory.mktemp("spec") / "local-standard-as-golden.yaml"
    path.write_text(owned, encoding="utf-8")
    return path


def _local(built: dict[str, bytes]) -> dict[str, bytes]:
    return {path: data for path, data in built.items() if path_layer(path) == "local"}


def _expected(files: list[str], inventory: dict[str, Any], profile: str) -> dict[str, str]:
    expected = expected_render(files, inventory, ["local"], profile)
    return {path: source for path, source in expected.items() if path_layer(path) == "local"}


def _golden_bytes(source: str) -> bytes:
    return (REPO_ROOT / GOLDEN_ROOT / source).read_bytes()


def _composed_paths(local_tree: dict[str, bytes]) -> list[tuple[str, str]]:
    """Every local path that a local kustomization lists, as (kustomization, target), without remote ones."""
    found: list[tuple[str, str]] = []
    for path, data in sorted(local_tree.items()):
        if PurePosixPath(path).name != "kustomization.yaml":
            continue
        document = yaml.safe_load(data) or {}
        for key in COMPOSED:
            for entry in document.get(key, []) or []:
                if "://" in str(entry) or str(entry).startswith("github.com"):
                    continue
                target = PurePosixPath(path).parent.joinpath(str(entry))
                found.append((path, _normalize(target)))
    return found


def _normalize(path: PurePosixPath) -> str:
    parts: list[str] = []
    for part in path.parts:
        if part == "..":
            parts.pop()
        elif part != ".":
            parts.append(part)
    return "/".join(parts)


def _exists(target: str, built: dict[str, bytes]) -> bool:
    return target in built or any(path.startswith(target + "/") for path in built)


def test_the_local_standard_render_holds_every_file_of_the_golden_local_layer(
    golden_spec: Path, files: list[str], inventory: dict[str, Any]
) -> None:
    missing = sorted(set(_expected(files, inventory, "standard")) - set(_local(tree(rendered(golden_spec)))))
    assert missing == [], f"{len(missing)} missing, first: {missing[:SHOWN]}"


def test_the_local_standard_render_holds_no_other_file_in_local(
    golden_spec: Path, files: list[str], inventory: dict[str, Any]
) -> None:
    extra = sorted(set(_local(tree(rendered(golden_spec)))) - set(_expected(files, inventory, "standard")))
    assert extra == [], f"{len(extra)} unknown, first: {extra[:SHOWN]}"


def test_each_local_file_of_the_standard_render_equals_the_golden_file(
    golden_spec: Path, files: list[str], inventory: dict[str, Any]
) -> None:
    built = _local(tree(rendered(golden_spec)))
    different = [
        path
        for path, source in sorted(_expected(files, inventory, "standard").items())
        if path in built and built[path] != _golden_bytes(source)
    ]
    assert different == [], f"{len(different)} differ, first: {different[:SHOWN]}"


def test_the_lite_render_holds_no_file_of_the_standard_profile(files: list[str], inventory: dict[str, Any]) -> None:
    built = set(_local(tree(rendered(EXAMPLES / "local-lite.yaml"))))
    standard_only = set(_expected(files, inventory, "standard")) - set(_expected(files, inventory, "lite"))
    leaked = sorted(built & standard_only)
    assert leaked == [], f"{len(leaked)} files of the standard profile, first: {leaked[:SHOWN]}"
    assert standard_only, "the inventory marks no file of the standard profile"


def test_the_lite_render_holds_every_file_of_the_lite_profile(files: list[str], inventory: dict[str, Any]) -> None:
    missing = sorted(set(_expected(files, inventory, "lite")) - set(_local(tree(rendered(EXAMPLES / "local-lite.yaml")))))
    assert missing == [], f"{len(missing)} missing, first: {missing[:SHOWN]}"


def test_the_standard_composition_of_the_golden_is_a_standard_only_file(
    files: list[str], inventory: dict[str, Any]
) -> None:
    """`local/k8s/standard/` composes Keycloak and Mailpit: a lite render must not hold it."""
    standard = "local/k8s/standard/kustomization.yaml"
    assert standard in _expected(files, inventory, "standard")
    assert standard not in _expected(files, inventory, "lite")


@pytest.mark.parametrize("example", ["local-lite.yaml", "local-standard.yaml"])
def test_every_resource_that_a_local_kustomization_lists_is_in_the_render(example: str) -> None:
    built = tree(rendered(EXAMPLES / example))
    broken = [
        f"{kustomization} lists {target}"
        for kustomization, target in _composed_paths(_local(built))
        if not _exists(target, built)
    ]
    assert broken == [], f"{len(broken)} dangling, first: {broken[:SHOWN]}"


def test_the_lite_render_composes_none_of_flux_keycloak_or_mailpit() -> None:
    built = _local(tree(rendered(EXAMPLES / "local-lite.yaml")))
    named = re.compile(r"(?i)flux|identity|keycloak|mail|gitops")
    composed = [
        f"{kustomization} lists {target}"
        for kustomization, target in _composed_paths(built)
        if named.search(target)
    ]
    assert composed == [], composed[:SHOWN]
    manifests = [
        path
        for path, data in sorted(built.items())
        if path.endswith((".yaml", ".yml"))
        and not path.startswith(NOT_A_MANIFEST_OF_THE_PROFILE)
        and (FLUX_API.search(data.decode("utf-8", "replace")) or STANDARD_IMAGE.search(data.decode("utf-8", "replace")))
    ]
    assert manifests == [], f"{len(manifests)} manifests name them, first: {manifests[:SHOWN]}"


def test_the_lite_render_has_no_vendored_flux() -> None:
    built = tree(rendered(EXAMPLES / "local-lite.yaml"))
    assert [path for path in built if path.startswith(FLUX_VENDOR)] == []


def test_the_vendor_sums_of_the_lite_render_are_the_golden_sums_without_flux() -> None:
    """S02 checks every listed file: a sum for a file the render lacks fails it."""
    built = tree(rendered(EXAMPLES / "local-lite.yaml"))
    golden = _golden_bytes("local/vendor/SHA256SUMS").decode("utf-8").splitlines(keepends=True)
    expected = "".join(line for line in golden if not line.split("  ", 1)[1].startswith("flux/"))
    assert SUMS in built, f"{SUMS} missing"
    assert built[SUMS].decode("utf-8") == expected
    listed = [line.split("  ", 1)[1].strip() for line in built[SUMS].decode("utf-8").splitlines()]
    assert [name for name in listed if f"local/vendor/{name}" not in built] == []


def test_the_vendor_sums_of_the_standard_render_are_the_golden_sums(golden_spec: Path) -> None:
    built = tree(rendered(golden_spec))
    assert built.get(SUMS) == _golden_bytes("local/vendor/SHA256SUMS")


def test_local_is_absent_when_local_is_not_a_target() -> None:
    built = tree(rendered(EXAMPLES / "gcp-only.yaml"))
    assert [path for path in built if path_layer(path) == "local"] == []
