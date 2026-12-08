"""The ignore rules keep the files that hold a cloud credential out of Git (spec 002, [SECU] review of wave 2; principle IX).

The blueprint and the golden repo share one `.gitignore`. Besides the secrets
of the local environment, it names what an OpenTofu or a GCP session leaves
next to the code: the variable files (`*.tfvars`, but not the committed
`*.tfvars.example`) and the credential files of a service account. The golden
repo is the render of the blueprint, so both files must be the same.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pathspec
import pytest
from render import EXAMPLES, rendered

ROOT = Path(__file__).resolve().parents[2]
BLUEPRINT = ROOT / "blueprints" / "saas-b2b" / ".gitignore"
GOLDEN = ROOT / "golden" / "saas-b2b" / ".gitignore"

IGNORED = [
    "terraform.tfvars",
    "gcp/envs/prod/terraform.tfvars",
    "gcp/bootstrap/prod.auto.tfvars",
    "terraform.tfvars.json",
    "gcp/envs/prod/prod.auto.tfvars.json",
    "gcp/policy/testdata/protection/terraform.tfvars.json",
    "credentials.json",
    "gcp/application-default-credentials.json",
    "my-service-account.json",
    "service-account-prod.json",
    "deploy-key.json",
    "gcp/ci-key.json",
]
KEPT = [
    "gcp/envs/prod/terraform.tfvars.example",
    "terraform.tfvars.example",
    "package.json",
    "tsconfig.json",
    "gcp/envs/prod/variables.tf",
    "gcp/policy/testdata/protection/lifted.auto.tfvars",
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


LIFTED = "gcp/policy/testdata/protection/lifted.auto.tfvars"


@pytest.mark.usefixtures("isolated_environment")
def test_git_add_all_on_a_render_keeps_the_tracked_test_fixture_of_the_gcp_layer(tmp_path: Path) -> None:
    """E14-5, SECU review of 2026-12-03: `*.tfvars` must not swallow `lifted.auto.tfvars`.

    The file is the failing case of S15 and of the tofu_teardown policy. In the
    repository of a user, `git add -A` after the copy would otherwise leave it
    out without a word (tests/golden/x01-standalone-copy.sh does exactly that).
    """
    project = tmp_path / "project"
    shutil.copytree(rendered(EXAMPLES / "golden.yaml"), project, ignore=shutil.ignore_patterns(".git"))
    assert (project / LIFTED).is_file()

    def git(*args: str) -> str:
        done = subprocess.run(["git", *args], cwd=project, check=True, capture_output=True, text=True)
        return done.stdout

    git("init", "-q")
    git("add", "-A")
    tracked = git("ls-files", "-z").split("\0")
    assert LIFTED in tracked
    assert not [name for name in tracked if name.endswith((".tfvars", ".tfvars.json")) and name != LIFTED]
