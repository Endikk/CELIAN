"""`project.repository`, the one project field that the golden inventory adds (T053; FR-001, FR-002; ADR-021).

The golden repo writes the Git repository that Config Sync reads as the
placeholder OWNER/REPO (gcp/k8s/bootstrap/root-sync.yaml), and the spec had no
field for it (specs/002-blueprint-spec-cli/golden-inventory.md). The field is
optional: the repository does not always exist when the interview runs. The
owner part follows the account rule of RS-15; the repository part is a
restriction that no source writes (letters, digits, dot, hyphen, underscore,
100 characters at most, and not . or ..), so a rare valid name may be refused,
never the other way round.
"""

from __future__ import annotations

from typing import Any

import pytest
from spec_testing import INVALID_DIR, VALID_DIR, findings_of, golden_spec, load_yaml

POINTER = "/project/repository"


def with_repository(value: Any) -> dict[str, Any]:
    spec = golden_spec()
    spec["project"]["repository"] = value
    return spec


def test_the_field_is_optional_without_the_gcp_target() -> None:
    spec = golden_spec()
    spec["targets"] = ["local"]
    del spec["gcp"], spec["hosting"], spec["project"]["repository"]
    assert findings_of(spec) == []


def test_the_field_is_required_with_the_gcp_target() -> None:
    """D1 of 2026-12-02: Config Sync reads the repository, root-sync.yaml is rendered from the spec."""
    spec = golden_spec()
    del spec["project"]["repository"]
    assert findings_of(spec) == [("/project", "required")]


@pytest.mark.parametrize(
    "value",
    [
        "celian-owners/saas-b2b",
        "a/b",
        "Acme-Corp/my.repo_1",
        "a/" + "r" * 100,
        "o" * 39 + "/repo",
        "a/.github",
        "a/b..c",
    ],
)
def test_a_well_formed_repository_is_accepted(value: str) -> None:
    assert findings_of(with_repository(value)) == []


@pytest.mark.parametrize(
    "value",
    [
        "",
        "a",
        "a/",
        "/b",
        "a/b/c",
        "https://github.com/a/b",
        "git@github.com:a/b",
        "a/b.git/",
        "-a/b",
        "a-/b",
        "a--b/c",
        "a_b/c",
        "a/..",
        "a/.",
        "a/b c",
        "a/b\n",
        "o" * 40 + "/repo",
        "a/" + "r" * 101,
    ],
)
def test_a_malformed_repository_is_refused(value: str) -> None:
    refused = [pointer for pointer, _keyword in findings_of(with_repository(value))]
    assert POINTER in refused, f"{value!r} was accepted"


@pytest.mark.parametrize("value", [12, None, ["a/b"], {"owner": "a"}])
def test_a_repository_that_is_not_a_string_is_refused(value: Any) -> None:
    assert (POINTER, "type") in findings_of(with_repository(value))


def test_the_field_sits_in_project_and_nowhere_else() -> None:
    spec = golden_spec()
    spec["repository"] = "a/b"
    assert ("/", "additionalProperties") in findings_of(spec)
    spec = golden_spec()
    spec["gcp"]["repository"] = "a/b"
    assert ("/gcp", "additionalProperties") in findings_of(spec)


def test_the_golden_example_names_its_repository() -> None:
    spec = load_yaml(VALID_DIR / "golden.yaml")
    assert spec["project"]["repository"] == "celian-owners/saas-b2b"


def test_an_invalid_example_shows_the_refusal() -> None:
    path = INVALID_DIR / "repository-pattern.yaml"
    text = path.read_text(encoding="utf-8")
    assert f"# expect: {POINTER} pattern" in text
    assert findings_of(load_yaml(path)) == [(POINTER, "pattern")]


def test_the_contract_lists_the_field() -> None:
    contract = (VALID_DIR.parents[2] / "specs/002-blueprint-spec-cli/contracts/spec-v1.md").read_text(encoding="utf-8")
    assert "`project.repository`" in contract
    assert "repository: celian-owners/saas-b2b" in contract
