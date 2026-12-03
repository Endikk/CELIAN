"""`celian generate` hands the three C4 blocks to Copier (spec 002, T085; FR-014).

The blueprint is the fixture of T009 plus one template that prints the three
keys `c4_context`, `c4_containers_local` and `c4_containers_gcp`.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from celian import generate as generate_module
from celian.c4 import c4_containers_gcp, c4_containers_local, c4_context
from celian.catalog import load_catalog
from celian.resolve import resolve
from celian.strict_yaml import load_spec
from celian_catalog_testing import REAL_CATALOG
from generate_testing import GOLDEN_SPEC, MINI, REPO, make_blueprint, request

pytestmark = pytest.mark.usefixtures("isolated_environment")

LOCAL_ONLY_SPEC = REPO / "schema" / "examples" / "valid" / "local-lite.yaml"
GCP_ONLY_SPEC = REPO / "schema" / "examples" / "valid" / "gcp-only.yaml"
SEPARATOR = "-----"
INDEPENDENT_OF_TARGETS = "ok\n"
C4_TEMPLATE = (
    "{{ c4_context }}\n" + SEPARATOR + "\n"
    "{{ c4_containers_local }}\n" + SEPARATOR + "\n"
    "{{ c4_containers_gcp }}\n"
)
# The fixture's own template names both targets; a one-target spec would fail on it.
FILES = {
    f"{MINI}/c4.txt.jinja": C4_TEMPLATE,
    f"{MINI}/resolved.txt.jinja": INDEPENDENT_OF_TARGETS,
}

def _rendered_blocks(tmp_path: Path, spec_path: Path) -> list[str]:
    blueprint = make_blueprint(tmp_path, extra_files=FILES)
    code = generate_module.generate(request(blueprint, tmp_path / "out", spec=spec_path))
    assert code == 0
    text = (tmp_path / "out" / "c4.txt").read_text(encoding="utf-8")
    return text.split(f"\n{SEPARATOR}\n")

def _resolved(spec_path: Path):  # type: ignore[no-untyped-def]
    spec = load_spec(spec_path, "spec").data
    return spec, resolve(spec, load_catalog(REAL_CATALOG), "spec")

def test_the_three_c4_blocks_reach_the_templates(tmp_path: Path) -> None:
    spec, resolution = _resolved(GOLDEN_SPEC)

    context, local, gcp = _rendered_blocks(tmp_path, GOLDEN_SPEC)

    assert context == c4_context(spec, resolution)
    assert local == c4_containers_local(spec, resolution)
    assert gcp.rstrip("\n") == c4_containers_gcp(spec, resolution).rstrip("\n")
    assert context.startswith("C4Context")
    assert local.startswith("C4Container")

def test_a_local_only_project_gets_an_empty_gcp_block(tmp_path: Path) -> None:
    spec, resolution = _resolved(LOCAL_ONLY_SPEC)

    context, local, gcp = _rendered_blocks(tmp_path, LOCAL_ONLY_SPEC)

    assert context == c4_context(spec, resolution)
    assert local == c4_containers_local(spec, resolution)
    assert gcp.strip() == ""

def test_a_gcp_only_project_gets_an_empty_local_block(tmp_path: Path) -> None:
    spec, resolution = _resolved(GCP_ONLY_SPEC)

    context, local, gcp = _rendered_blocks(tmp_path, GCP_ONLY_SPEC)

    assert context == c4_context(spec, resolution)
    assert local == ""
    assert gcp.rstrip("\n") == c4_containers_gcp(spec, resolution).rstrip("\n")

def test_the_integrator_can_still_override_a_c4_key(tmp_path: Path) -> None:
    blueprint = make_blueprint(tmp_path, extra_files=FILES)
    extra = {"c4_context": "custom"}

    code = generate_module.generate(request(blueprint, tmp_path / "out", extra_data=extra))

    assert code == 0
    text = (tmp_path / "out" / "c4.txt").read_text(encoding="utf-8")
    assert text.startswith("custom\n")
