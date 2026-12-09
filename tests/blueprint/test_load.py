"""The expected load changes the gcp layer, and only the gcp layer (decision of Lucas, 2026-12-09).

`load` is small, medium or large (spec `load`, question `load`). The blueprint
reads it under the gcp target only:

| load   | Cloud SQL                                | API and front          | PDB | spread across zones |
| ------ | ---------------------------------------- | ---------------------- | --- | ------------------- |
| small  | ZONAL                                    | 1 replica              | no  | no                  |
| medium | ZONAL                                    | 2 replicas             | yes | yes                 |
| large  | REGIONAL, shared-core tiers refused      | 2 replicas             | yes | yes                 |

The Kubernetes part lives in the prod overlay of the common layer
(k8s/overlays/prod), which only the gcp target composes: the render of the
common layer and the render of gcp stay equal (S07), and the local layer, built
on k8s/overlays/local, keeps one replica whatever the load.

Specs: `golden.yaml` is small, `gcp-medium.yaml` has both targets, and
`gcp-large.yaml` has the gcp target alone.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml
from render import EXAMPLES, REPO, rendered, tree

pytestmark = pytest.mark.usefixtures("isolated_environment")

SMALL, MEDIUM, LARGE = EXAMPLES / "golden.yaml", EXAMPLES / "gcp-medium.yaml", EXAMPLES / "gcp-large.yaml"
BLUEPRINT = REPO / "blueprints" / "saas-b2b"
OVERLAY = "k8s/overlays/prod"
DATABASE = "gcp/modules/database"
ROOT = "gcp/envs/prod"
APPS = ("api", "front")
SHARED_CORE = ("db-f1-micro", "db-g1-small")
ZONE_KEY = "topology.kubernetes.io/zone"
# The sources that the README of the gcp layer cites for the three facts of the decision (read on 2026-12-09).
SOURCES = (
    "https://cloud.google.com/sql/sla",
    "https://docs.cloud.google.com/sql/docs/postgres/high-availability",
    "https://kubernetes.io/docs/tasks/run-application/configure-pdb/",
    "https://docs.cloud.google.com/kubernetes-engine/docs/how-to/gke-zonal-topology",
)
QUOTES = (
    "Shared-core Instances and single-zone Instances are excluded from the Covered Service.",
    "In the event of an instance or zone failure, the standby instance becomes the new primary instance.",
    "An HA-configured instance costs twice as much as a standalone instance.",
    "You can specify only one of maxUnavailable and minAvailable in a single PodDisruptionBudget.",
)


def _text(built: dict[str, bytes], name: str) -> str:
    assert name in built, f"{name} is not in the render"
    return built[name].decode("utf-8")


def _yaml(built: dict[str, bytes], name: str) -> Any:
    return yaml.safe_load(_text(built, name))


def _patch_ops(kustomization: dict[str, Any], app: str) -> list[dict[str, Any]]:
    """The JSON patch operations that the overlay applies to the Deployment `app`."""
    ops: list[dict[str, Any]] = []
    for patch in kustomization.get("patches", []):
        if patch["target"].get("kind") == "Deployment" and patch["target"].get("name") == app:
            ops.extend(yaml.safe_load(patch["patch"]))
    return ops


def _op(ops: list[dict[str, Any]], path: str) -> dict[str, Any]:
    found = [one for one in ops if one["path"] == path]
    assert len(found) == 1, f"one operation on {path}, found {len(found)}"
    return found[0]


# The Kubernetes part.


def test_a_small_load_leaves_the_prod_overlay_as_it_was() -> None:
    built = tree(rendered(SMALL))
    kustomization = _yaml(built, f"{OVERLAY}/kustomization.yaml")

    assert kustomization["resources"] == ["../../base"]
    assert "patches" not in kustomization
    assert f"{OVERLAY}/pdb.yaml" not in built
    assert "topologySpreadConstraints" not in _text(built, f"{OVERLAY}/kustomization.yaml")


@pytest.mark.parametrize("spec", [MEDIUM, LARGE], ids=["medium", "large"])
def test_a_medium_or_large_load_runs_two_replicas_spread_across_zones(spec: Path) -> None:
    kustomization = _yaml(tree(rendered(spec)), f"{OVERLAY}/kustomization.yaml")

    for app in APPS:
        ops = _patch_ops(kustomization, app)
        assert _op(ops, "/spec/replicas")["value"] == 2
        spread = _op(ops, "/spec/template/spec/topologySpreadConstraints")["value"]
        assert len(spread) == 1
        assert spread[0]["topologyKey"] == ZONE_KEY
        assert spread[0]["maxSkew"] == 1
        assert spread[0]["whenUnsatisfiable"] == "ScheduleAnyway"
        assert spread[0]["labelSelector"] == {"matchLabels": {"app.kubernetes.io/name": app}}


@pytest.mark.parametrize("spec", [MEDIUM, LARGE], ids=["medium", "large"])
def test_a_medium_or_large_load_adds_one_budget_per_deployment(spec: Path) -> None:
    built = tree(rendered(spec))
    kustomization = _yaml(built, f"{OVERLAY}/kustomization.yaml")
    budgets = list(yaml.safe_load_all(_text(built, f"{OVERLAY}/pdb.yaml")))

    assert "pdb.yaml" in kustomization["resources"]
    assert [one["metadata"]["name"] for one in budgets] == list(APPS)
    for budget in budgets:
        assert budget["apiVersion"] == "policy/v1"
        assert budget["kind"] == "PodDisruptionBudget"
        assert budget["spec"]["minAvailable"] == 1
        assert "maxUnavailable" not in budget["spec"]
        assert budget["spec"]["selector"] == {
            "matchLabels": {"app.kubernetes.io/name": budget["metadata"]["name"]}
        }


def test_the_local_layer_keeps_one_replica_whatever_the_load() -> None:
    built = tree(rendered(MEDIUM))

    assert "local/k8s/lite/kustomization.yaml" in built or "local/k8s/standard/kustomization.yaml" in built
    for name in (f"k8s/overlays/local/kustomization.yaml", "k8s/base/api.yaml", "k8s/base/front.yaml"):
        text = _text(built, name)
        assert "PodDisruptionBudget" not in text
        assert "topologySpreadConstraints" not in text
        assert "value: 2" not in text
    assert not [name for name in built if name.startswith("k8s/overlays/local/") and name.endswith("pdb.yaml")]
    for name in ("k8s/base/api.yaml", "k8s/base/front.yaml"):
        assert re.search(r"^  replicas: 1$", _text(built, name), re.MULTILINE)


def test_a_gcp_only_render_of_a_large_load_has_the_budgets_and_no_local_layer() -> None:
    built = tree(rendered(LARGE))

    assert f"{OVERLAY}/pdb.yaml" in built
    assert not [name for name in built if name.startswith("local/")]


def test_a_local_only_render_has_no_trace_of_the_load() -> None:
    built = tree(rendered(EXAMPLES / "local-lite.yaml"))

    assert not [name for name in built if name.startswith("k8s/overlays/prod")]
    traces = [
        name
        for name, data in built.items()
        if name not in {".copier-answers.yml", "celian.lock.yaml"} and re.search(rb"\bPodDisruptionBudget\b", data)
    ]
    assert traces == []


def test_the_budget_kind_has_a_schema_for_the_offline_check() -> None:
    sums = (BLUEPRINT / "tests/schemas/SHA256SUMS").read_text(encoding="utf-8")
    regenerate = (BLUEPRINT / "tests/schemas/regenerate.sh").read_text(encoding="utf-8")

    assert (BLUEPRINT / "tests/schemas/kubernetes/poddisruptionbudget-policy-v1.json").is_file()
    assert "kubernetes/poddisruptionbudget-policy-v1.json" in sums
    assert "poddisruptionbudget-policy-v1" in regenerate


# The OpenTofu part.


def _gcp_module(spec: Path, name: str) -> str:
    return _text(tree(rendered(spec)), name)


@pytest.mark.parametrize("spec", [SMALL, MEDIUM, LARGE], ids=["small", "medium", "large"])
def test_the_database_module_reads_its_availability_from_a_variable(spec: Path) -> None:
    main = _gcp_module(spec, f"{DATABASE}/main.tf")
    variables = _gcp_module(spec, f"{DATABASE}/variables.tf")

    assert re.search(r"availability_type\s+= var\.availability_type\b", main)
    assert 'availability_type           = "ZONAL"' not in main
    assert 'variable "availability_type"' in variables
    block = variables.split('variable "availability_type"', 1)[1].split("\nvariable ", 1)[0]
    assert "default" not in block
    assert re.search(r'regex\("\^\(ZONAL\|REGIONAL\)\$", var\.availability_type\)', block)


def test_the_database_module_refuses_a_shared_core_tier_in_high_availability() -> None:
    main = _gcp_module(LARGE, f"{DATABASE}/main.tf")
    block = main.split('resource "google_sql_database_instance" "main"', 1)[1].split("\n}\n", 1)[0]

    assert "precondition" in block
    precondition = block.split("precondition", 1)[1]
    assert "REGIONAL" in precondition
    for tier in SHARED_CORE:
        assert tier in precondition


@pytest.mark.parametrize(
    ("spec", "expected"),
    [(SMALL, "ZONAL"), (MEDIUM, "ZONAL"), (LARGE, "REGIONAL")],
    ids=["small", "medium", "large"],
)
def test_the_root_derives_the_availability_from_the_load(spec: Path, expected: str) -> None:
    built = tree(rendered(spec))
    main = _text(built, f"{ROOT}/main.tf")
    variables = _text(built, f"{ROOT}/variables.tf")
    example = _text(built, f"{ROOT}/terraform.tfvars.example")
    load = yaml.safe_load(spec.read_text(encoding="utf-8")).get("load", "small")

    assert re.search(r'availability_type\s+= var\.load == "large" \? "REGIONAL" : "ZONAL"', main)
    block = variables.split('variable "load"', 1)[1].split("\nvariable ", 1)[0]
    assert "default" not in block
    assert re.search(r'regex\("\^\(small\|medium\|large\)\$", var\.load\)', block)
    assert re.search(rf'^load\s+= "{load}"$', example, re.MULTILINE)
    assert expected == ("REGIONAL" if load == "large" else "ZONAL")


def test_the_gcp_readme_gives_the_cost_the_sla_and_the_sources() -> None:
    readme = _gcp_module(LARGE, "gcp/README.md")

    for source in SOURCES:
        assert source in readme, source
    for quote in QUOTES:
        assert quote in readme, quote
    assert "2026-12-09" in readme
    assert "small" in readme and "medium" in readme and "large" in readme


def test_the_source_comments_of_the_module_cite_the_sla_and_the_pdb_rule() -> None:
    main = (BLUEPRINT / "{% if 'gcp' in targets %}gcp{% endif %}/modules/database/main.tf").read_text(encoding="utf-8")

    assert "https://cloud.google.com/sql/sla" in main
    assert QUOTES[0] in main
