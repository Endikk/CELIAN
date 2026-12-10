"""The expected load of the project, `load` at the root of the spec (decision of Lucas, 2026-12-09).

`load` is an abstract choice, like `profile`: small, medium or large. It decides
the size of the gcp layer (Cloud SQL availability, replicas, disruption budget,
spread across zones), so it is allowed with the gcp target and forbidden
without it. It is optional: a spec written before the field existed stays
valid, and the blueprint reads the absence as small.
"""

from __future__ import annotations

import pytest
from spec_testing import INVALID_DIR, VALID_DIR, findings_of, golden_spec, load_yaml

LOADS = ("small", "medium", "large")


@pytest.mark.parametrize("value", LOADS)
def test_each_load_is_accepted_with_the_gcp_target(value: str) -> None:
    spec = golden_spec()
    spec["load"] = value

    assert findings_of(spec) == []


def test_a_spec_without_load_stays_valid() -> None:
    assert "load" not in golden_spec()
    assert findings_of(golden_spec()) == []


@pytest.mark.parametrize("value", ["tiny", "Small", "", 3, None])
def test_a_load_outside_the_three_is_refused(value: object) -> None:
    spec = golden_spec()
    spec["load"] = value

    assert ("/load", "enum") in findings_of(spec) or ("/load", "type") in findings_of(spec)


def test_load_is_forbidden_without_the_gcp_target() -> None:
    spec = golden_spec()
    spec["targets"] = ["local"]
    del spec["gcp"], spec["hosting"]
    spec["load"] = "large"

    assert findings_of(spec) == [("/load", "not")]


def test_the_examples_of_each_load_exist_and_carry_it() -> None:
    assert load_yaml(VALID_DIR / "golden.yaml")["load"] == "small"
    assert load_yaml(VALID_DIR / "gcp-medium.yaml")["load"] == "medium"
    assert load_yaml(VALID_DIR / "gcp-large.yaml")["load"] == "large"


def test_the_invalid_examples_of_load_exist() -> None:
    assert (INVALID_DIR / "load-unknown.yaml").is_file()
    assert (INVALID_DIR / "load-without-gcp.yaml").is_file()
