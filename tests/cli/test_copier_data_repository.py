"""`project.repository` reaches the data of Copier (D1 of the DSI, 2026-12-02).

`gcp/k8s/bootstrap/root-sync.yaml` goes back to the blueprint and is rendered
entirely from the spec, so the repository is a datum of every render that has
the gcp target. Without gcp the field is optional: given when the spec holds
it, absent otherwise, the way `gcp_project_id` is absent without gcp.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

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


def test_the_repository_of_a_gcp_spec_is_a_datum() -> None:
    assert _data("golden.yaml")["repository"] == "celian-owners/saas-b2b"


def test_a_gcp_only_spec_gives_its_repository() -> None:
    assert _data("gcp-only.yaml")["repository"] == "celian-owners/example"


def test_a_local_spec_without_repository_gives_no_key() -> None:
    assert "repository" not in _data("local-lite.yaml")
