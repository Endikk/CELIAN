"""Packaging contract of the celian CLI (spec 002, T004; FR-017, ADR-003).

These tests read files only: nothing is installed and nothing is executed
beyond importing the package from apps/cli/src.
"""

from __future__ import annotations

import ast
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
import yaml
from packaging.requirements import Requirement
from packaging.version import Version

REPO = Path(__file__).resolve().parents[2]
PYPROJECT = REPO / "apps" / "cli" / "pyproject.toml"
LOCK = REPO / "apps" / "cli" / "requirements.lock"
SOURCES = REPO / "apps" / "cli" / "src"
PRE_COMMIT = REPO / ".pre-commit-config.yaml"
HOOKS_WITH_THE_LOCK = ("cli-tests", "blueprint-tests", "spec-check")

PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==(\S+?)(?: \\)?$")


def _normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _project() -> dict[str, Any]:
    with PYPROJECT.open("rb") as handle:
        data: dict[str, Any] = tomllib.load(handle)
    project: dict[str, Any] = data["project"]
    return project


def _lock_blocks() -> dict[str, tuple[str, list[str]]]:
    """Map each pinned name to its version and its hash lines."""
    blocks: dict[str, tuple[str, list[str]]] = {}
    current = ""
    for line in LOCK.read_text(encoding="utf-8").splitlines():
        match = PIN.match(line)
        if match:
            current = _normalize(match.group(1))
            blocks[current] = (match.group(2), [])
        elif line.strip().startswith("--hash=") and current:
            blocks[current][1].append(line.strip().removesuffix(" \\"))
    return blocks


def _hook_pins(hook_id: str) -> dict[str, str]:
    config = yaml.safe_load(PRE_COMMIT.read_text(encoding="utf-8"))
    for repo in config["repos"]:
        for hook in repo.get("hooks", []):
            if hook["id"] == hook_id:
                pins: dict[str, str] = {}
                for entry in hook.get("additional_dependencies", []):
                    name, _, version = entry.partition("==")
                    pins[_normalize(name)] = version
                return pins
    pytest.fail(f"hook {hook_id} is missing from .pre-commit-config.yaml")


def test_package_requires_python_3_12_or_more() -> None:
    assert _project()["requires-python"].replace(" ", "") == ">=3.12"


def test_package_has_no_uv_in_its_sources() -> None:
    files = sorted(SOURCES.rglob("*.py"))
    assert files, "apps/cli/src holds no Python file"
    offenders = [
        str(path.relative_to(REPO))
        for path in files
        if re.search(r"\buv\b", path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_copier_is_capped_below_10() -> None:
    copier = [
        Requirement(text)
        for text in _project()["dependencies"]
        if _normalize(Requirement(text).name) == "copier"
    ]
    assert len(copier) == 1
    assert Version("9.19.1") in copier[0].specifier
    assert Version("10.0.0") not in copier[0].specifier
    assert Version("9.99.0") in copier[0].specifier


def test_single_entry_point_named_celian() -> None:
    assert _project()["scripts"] == {"celian": "celian.cli:main"}


def test_only_the_ten_commands_validate_to_commit() -> None:
    """U28 of research/r2-mise-a-jour.md (spec 003, T017): `update` joins the two commands.

    In spec 004, `doctor` (T004) and `answers` (T008) join them, then `adr-write`
    and `adr-check` (T009), then `check` (T013), then `commit` (T014)
    (contracts/cli-plugin.md). Lot 8 of phase 5 adds `web`, the local page.
    """
    from celian import cli

    expected = (
        "validate",
        "generate",
        "update",
        "doctor",
        "web",
        "answers",
        "adr-write",
        "adr-check",
        "check",
        "commit",
    )
    assert tuple(cli.COMMANDS) == expected
    with pytest.raises(SystemExit) as excinfo:
        cli.main(["upgrade"])
    assert excinfo.value.code == 2


def test_generate_without_arguments_is_a_usage_error_with_exit_2(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from celian import cli

    with pytest.raises(SystemExit) as excinfo:
        cli.main(["generate"])

    assert excinfo.value.code == 2
    assert "not delivered yet" not in capsys.readouterr().err


def test_lock_pins_every_package_with_hashes() -> None:
    blocks = _lock_blocks()
    assert blocks, "apps/cli/requirements.lock holds no pinned package"
    without_hash = [name for name, (_, hashes) in blocks.items() if not hashes]
    assert without_hash == []
    for _, hashes in blocks.values():
        assert all(re.fullmatch(r"--hash=sha256:[0-9a-f]{64}", item) for item in hashes)


def test_lock_header_keeps_the_command_without_a_frozen_date() -> None:
    header = "\n".join(LOCK.read_text(encoding="utf-8").splitlines()[:6])
    assert "uv pip compile apps/cli/pyproject.toml" in header
    assert "--generate-hashes" in header
    assert "exclude-newer" not in header


def test_lock_satisfies_every_direct_dependency() -> None:
    project = _project()
    requirements = list(project["dependencies"]) + list(
        project["optional-dependencies"]["test"]
    )
    blocks = _lock_blocks()
    for text in requirements:
        requirement = Requirement(text)
        name = _normalize(requirement.name)
        assert name in blocks, f"{name} is missing from the lock"
        assert Version(blocks[name][0]) in requirement.specifier


@pytest.mark.parametrize("hook_id", HOOKS_WITH_THE_LOCK)
def test_hook_pins_are_the_lock_versions(hook_id: str) -> None:
    pins = _hook_pins(hook_id)
    blocks = _lock_blocks()
    assert pins, f"hook {hook_id} pins no dependency"
    assert {name: version for name, (version, _) in blocks.items()} == pins


# Import names that differ from the name of their distribution.
DISTRIBUTION_OF = {"yaml": "pyyaml"}


def test_every_imported_package_is_declared() -> None:
    """E17-6 (spec 003): a third-party package that apps/cli/src imports is a direct
    dependency of apps/cli/pyproject.toml, not a dependency of Copier by chance."""
    imported: set[str] = set()
    for path in sorted(SOURCES.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.partition(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                imported.add(node.module.partition(".")[0])
    third_party = {
        name
        for name in imported
        if name not in sys.stdlib_module_names and name not in {"__future__", "celian"}
    }
    declared = {
        _normalize(Requirement(text).name) for text in _project()["dependencies"]
    }
    missing = sorted(
        name
        for name in third_party
        if _normalize(DISTRIBUTION_OF.get(name, name)) not in declared
    )
    assert missing == []
