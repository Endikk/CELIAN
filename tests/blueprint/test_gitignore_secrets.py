"""The ignore rules keep the files that hold a cloud credential out of Git (spec 002, [SECU] review of wave 2; principle IX).

The blueprint and the golden repo share one `.gitignore`. Besides the secrets
of the local environment, it names what an OpenTofu or a GCP session leaves
next to the code: the variable files (`*.tfvars`, but not the committed
`*.tfvars.example`) and the credential files of a service account. The golden
repo is the render of the blueprint, so both files must be the same.
"""

from __future__ import annotations

from pathlib import Path

import pathspec
import pytest

ROOT = Path(__file__).resolve().parents[2]
BLUEPRINT = ROOT / "blueprints" / "saas-b2b" / ".gitignore"
GOLDEN = ROOT / "golden" / "saas-b2b" / ".gitignore"

IGNORED = [
    "terraform.tfvars",
    "gcp/tofu/terraform.tfvars",
    "gcp/bootstrap/prod.auto.tfvars",
    "credentials.json",
    "gcp/application-default-credentials.json",
    "my-service-account.json",
    "service-account-prod.json",
    "deploy-key.json",
    "gcp/ci-key.json",
]
KEPT = [
    "gcp/tofu/terraform.tfvars.example",
    "terraform.tfvars.example",
    "package.json",
    "tsconfig.json",
    "gcp/tofu/variables.tf",
]


def spec_of(path: Path) -> pathspec.PathSpec:
    return pathspec.PathSpec.from_lines("gitignore", path.read_text(encoding="utf-8").splitlines())


@pytest.mark.parametrize("path", [BLUEPRINT, GOLDEN], ids=["blueprint", "golden"])
@pytest.mark.parametrize("name", IGNORED)
def test_a_credential_or_variable_file_is_ignored(path: Path, name: str) -> None:
    assert spec_of(path).match_file(name), f"{name} is not ignored by {path.relative_to(ROOT)}"


@pytest.mark.parametrize("path", [BLUEPRINT, GOLDEN], ids=["blueprint", "golden"])
@pytest.mark.parametrize("name", KEPT)
def test_a_file_that_must_stay_versioned_is_not_ignored(path: Path, name: str) -> None:
    assert not spec_of(path).match_file(name), f"{name} is ignored by {path.relative_to(ROOT)}"


def test_the_golden_ignore_file_is_the_blueprint_one() -> None:
    assert GOLDEN.read_bytes() == BLUEPRINT.read_bytes()
