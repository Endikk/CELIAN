"""What the gcp target adds to `project` (D1 and D2 of the DSI, 2026-12-02).

Under the gcp target `project.repository` is required (Config Sync reads it)
and `project.name` takes 4 to 20 characters, the bound of `name` in
gcp/envs/prod/variables.tf and gcp/bootstrap/variables.tf (`^[a-z][a-z0-9-]{2,18}[a-z0-9]$`,
because `<name>-prod-plan` and `<name>-prod-gke` must fit the 30 characters of a service
account id). Without gcp the name keeps its 3 to 40 characters and the
repository stays optional.
"""

from __future__ import annotations

from typing import Any

import pytest
from spec_testing import INVALID_DIR, VALID_DIR, findings_of, golden_spec, load_yaml

NAME = "/project/name"


def gcp_spec(name: str) -> dict[str, Any]:
    spec = golden_spec()
    spec["project"]["name"] = name
    return spec


def local_spec(name: str) -> dict[str, Any]:
    spec = golden_spec()
    spec["targets"] = ["local"]
    del spec["gcp"], spec["hosting"], spec["project"]["repository"]
    spec["project"]["name"] = name
    return spec


@pytest.mark.parametrize("name", ["abcd", "a-b-c", "a" * 20, "saas-b2b"])
def test_a_name_of_4_to_20_characters_is_accepted_with_gcp(name: str) -> None:
    assert findings_of(gcp_spec(name)) == []


def test_a_name_of_3_characters_is_refused_with_gcp() -> None:
    assert (NAME, "minLength") in findings_of(gcp_spec("abc"))


@pytest.mark.parametrize("length", [21, 40])
def test_a_name_of_21_or_more_characters_is_refused_with_gcp(length: int) -> None:
    assert (NAME, "maxLength") in findings_of(gcp_spec("a" * length))


@pytest.mark.parametrize("name", ["abc", "a" * 21, "a" * 40])
def test_the_name_bounds_do_not_apply_without_gcp(name: str) -> None:
    assert findings_of(local_spec(name)) == []


def test_a_name_of_41_characters_is_still_refused_without_gcp() -> None:
    assert (NAME, "maxLength") in findings_of(local_spec("a" * 41))


@pytest.mark.parametrize(
    "example, pointer, keyword",
    [
        ("gcp-without-repository.yaml", "/project", "required"),
        ("gcp-name-too-short.yaml", NAME, "minLength"),
        ("gcp-name-too-long.yaml", NAME, "maxLength"),
    ],
)
def test_the_examples_show_each_refusal_once(example: str, pointer: str, keyword: str) -> None:
    path = INVALID_DIR / example
    assert f"# expect: {pointer} {keyword}" in path.read_text(encoding="utf-8")
    assert findings_of(load_yaml(path)) == [(pointer, keyword)]


def test_every_valid_example_with_gcp_names_its_repository() -> None:
    for path in sorted(VALID_DIR.glob("*.yaml")):
        spec = load_yaml(path)
        if "gcp" in spec["targets"]:
            assert "repository" in spec["project"], path.name
