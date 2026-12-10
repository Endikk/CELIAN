"""`load` reaches the data of Copier (decision of Lucas, 2026-12-09).

The blueprint reads `load` only under the gcp target. A spec without the field
is a spec written before it existed: Copier gets `small`, which is what the
gcp layer was before the field. A local spec gives no key, as it gives no
`gcp_region`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from celian.catalog import load_catalog
from celian.copier_run import copier_data
from celian.resolve import resolve
from celian.strict_yaml import load_spec
from celian_catalog_testing import REAL_CATALOG

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "schema" / "examples" / "valid"


def _data(example: str) -> dict[str, Any]:
    spec = load_spec(EXAMPLES / example, example).data
    resolution = resolve(spec, load_catalog(REAL_CATALOG), example)
    return copier_data(spec, resolution)


@pytest.mark.parametrize(
    ("example", "expected"),
    [("golden.yaml", "small"), ("gcp-medium.yaml", "medium"), ("gcp-large.yaml", "large")],
)
def test_the_load_of_the_spec_is_a_datum(example: str, expected: str) -> None:
    assert _data(example)["load"] == expected


def test_a_gcp_spec_without_load_gives_small() -> None:
    assert _data("gcp-only.yaml")["load"] == "small"


def test_a_local_spec_gives_no_key() -> None:
    assert "load" not in _data("local-lite.yaml")
