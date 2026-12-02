"""No service name of the catalog in a brick field or a key (T016; FR-002; US-003; H9).

The services are read from catalog/*.yaml when the test runs. A name is refused
as the value of a brick field and as a key of `components` or `hosting`; it is
accepted in the free text of `project.description` and of a `reason`.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from spec_testing import CATALOG_DIR, findings_of, golden_spec, load_yaml

BRICKS = ("database", "cache", "gateway", "secrets")


def _services(node: Any) -> Iterator[str]:
    """Every string stored under a `service` key, at any depth."""
    if isinstance(node, dict):
        for key, child in node.items():
            if key == "service" and isinstance(child, str):
                yield child
            else:
                yield from _services(child)
    elif isinstance(node, list):
        for child in node:
            yield from _services(child)


def _names() -> list[str]:
    """Each service as written, and the part before its first comma."""
    names: set[str] = set()
    for path in sorted(CATALOG_DIR.glob("*.yaml")):
        for service in _services(load_yaml(path)):
            names.add(service)
            names.add(service.split(",")[0].strip())
    return sorted(names)


NAMES = _names()


def test_the_catalog_gives_service_names() -> None:
    assert len(NAMES) >= 5


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("brick", BRICKS)
def test_a_service_name_as_the_value_of_a_brick_field_is_refused(name: str, brick: str) -> None:
    spec = golden_spec()
    spec["components"][brick] = name
    assert findings_of(spec) == [(f"/components/{brick}", "enum")]


@pytest.mark.parametrize("name", NAMES)
def test_a_service_name_as_a_key_of_components_is_refused(name: str) -> None:
    spec = golden_spec()
    spec["components"][name] = "anything"
    assert findings_of(spec) == [("/components", "additionalProperties")]


@pytest.mark.parametrize("name", NAMES)
def test_a_service_name_as_a_key_of_hosting_is_refused(name: str) -> None:
    spec = golden_spec()
    spec["hosting"][name] = {"mode": "managed", "reason": "Une raison."}
    assert findings_of(spec) == [("/hosting", "additionalProperties")]


@pytest.mark.parametrize("name", NAMES)
def test_a_service_name_in_the_description_is_accepted(name: str) -> None:
    spec = golden_spec()
    spec["project"]["description"] = f"Passerelle de test avec {name}."
    assert findings_of(spec) == []


@pytest.mark.parametrize("name", NAMES)
def test_a_service_name_in_a_reason_is_accepted(name: str) -> None:
    spec = golden_spec()
    spec["hosting"]["gateway"]["reason"] = f"Le catalogue propose {name}."
    assert findings_of(spec) == []
