"""The CI and the repository settings of the generated project (spec 002, T100; FR-020; S17; ADR-023).

Three renders carry the checks: a PC and GCP (`both-lite`), a PC alone
(`local-lite`) and GCP alone (`gcp-only`). What they hold:

- `e2e-lite` follows the local target. `gcp-on-kind` needs both targets,
  because E16 reads `local/kind/cluster.yaml` and the Gateway API CRDs of the
  local layer, and kind itself is installed from `local/scripts/lib/` (E13-7).
  It lives in a workflow of its own, away from the `id-token: write` of
  `gcp-plan.yml`.
- No workflow but `gcp-plan.yml` plans, applies or destroys, and none holds a
  cloud identity (principle X). Every action is pinned by a full commit SHA
  (S17, extended to the generated project).
- `scripts/github/apply-settings.sh` and `.github/rulesets/main.json` are in
  every render. The script passes `bash -n` and shellcheck, holds no token, and
  the README says when to run it. The ruleset asks for the review of the code
  owners and names, as required checks, only jobs that the render carries.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml
from render import EXAMPLES, rendered

pytestmark = pytest.mark.usefixtures("isolated_environment")

BOTH = EXAMPLES / "both-lite.yaml"
LOCAL = EXAMPLES / "local-lite.yaml"
GCP = EXAMPLES / "gcp-only.yaml"
ALL = {"both": BOTH, "local": LOCAL, "gcp": GCP}

WORKFLOWS = ".github/workflows"
PLAN_WORKFLOW = "gcp-plan.yml"
KIND_WORKFLOW = "gcp-on-kind.yml"
SETTINGS_SCRIPT = "scripts/github/apply-settings.sh"
RULESET = ".github/rulesets/main.json"

PLAN_OR_APPLY = re.compile(r"(^|[^\w-])(tofu|terraform)([^\w-].*[^\w-])?(plan|apply|destroy)([^\w-]|$)")
CLOUD_IDENTITY = re.compile(
    r"google-github-actions/auth|credentials_json|workload_identity_provider"
    r"|GOOGLE_APPLICATION_CREDENTIALS|GOOGLE_GHA_CREDS_PATH|CLOUDSDK_AUTH|gcloud\s+auth"
)
OIDC = re.compile(r"id-token:\s*write")
OTHER_SECRET = re.compile(r"secrets\.(?!GITHUB_TOKEN([^\w]|$))")
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
A_TOKEN = re.compile(
    r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_|GH_TOKEN|GITHUB_TOKEN|GH_ENTERPRISE_TOKEN|Authorization|auth\s+token",
    re.IGNORECASE,
)
SHOWN = 20


def _workflows(root: Path) -> dict[str, dict[str, Any]]:
    folder = root / WORKFLOWS
    return {
        path.name: yaml.safe_load(path.read_text(encoding="utf-8"))
        for path in sorted(folder.glob("*.yml"))
    }


def _jobs(root: Path) -> dict[str, tuple[str, dict[str, Any]]]:
    """Job id to (workflow file, job), over every workflow of the render."""
    found: dict[str, tuple[str, dict[str, Any]]] = {}
    for name, workflow in _workflows(root).items():
        for job_id, job in (workflow.get("jobs") or {}).items():
            found[job_id] = (name, job)
    return found


def _job_names(root: Path) -> set[str]:
    return {str(job.get("name", job_id)) for job_id, (_, job) in _jobs(root).items()}


def _code_lines(path: Path) -> list[tuple[int, str]]:
    """The lines of a file with the YAML comments removed: a comment may name a forbidden command."""
    lines = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        code = re.sub(r"^\s*#.*$", "", line)
        code = re.sub(r"\s#.*$", "", code)
        if code.strip():
            lines.append((number, code))
    return lines


# Which jobs, under which targets.


def test_e2e_lite_follows_the_local_target() -> None:
    assert "e2e-lite" in _jobs(rendered(BOTH))
    assert "e2e-lite" in _jobs(rendered(LOCAL))
    assert "e2e-lite" not in _jobs(rendered(GCP))


def test_gcp_on_kind_needs_both_targets() -> None:
    assert "gcp-on-kind" in _jobs(rendered(BOTH))
    assert "gcp-on-kind" not in _jobs(rendered(LOCAL))
    assert "gcp-on-kind" not in _jobs(rendered(GCP))
    assert not (rendered(LOCAL) / WORKFLOWS / KIND_WORKFLOW).exists()
    assert not (rendered(GCP) / WORKFLOWS / KIND_WORKFLOW).exists()


def test_gcp_on_kind_has_a_workflow_of_its_own_without_the_oidc_token() -> None:
    root = rendered(BOTH)
    file, _ = _jobs(root)["gcp-on-kind"]
    assert file == KIND_WORKFLOW
    assert file != PLAN_WORKFLOW
    assert not OIDC.search("\n".join(text for _, text in _code_lines(root / WORKFLOWS / file)))


def test_gcp_on_kind_runs_e16_on_the_commit_under_test() -> None:
    root = rendered(BOTH)
    text = (root / WORKFLOWS / KIND_WORKFLOW).read_text(encoding="utf-8")
    assert "bash gcp/tests/e16-configsync-kind.sh" in text
    assert "tests/tools/install.sh" in text and "kind kubectl" in text
    assert "E16_REVISION" in text and "github.event.pull_request.head.sha" in text
    assert "persist-credentials: false" in text
    workflow = yaml.safe_load(text)
    assert workflow["permissions"] == {"contents": "read"}


def test_gcp_on_kind_says_why_it_does_not_run_on_a_private_repository() -> None:
    root = rendered(BOTH)
    workflow = _workflows(root)[KIND_WORKFLOW]
    steps = workflow["jobs"]["gcp-on-kind"]["steps"]
    e16 = [step for step in steps if "e16-configsync-kind.sh" in str(step.get("run", ""))]
    assert len(e16) == 1
    # The probe is what E16 needs: a read of the repository without a credential,
    # which a private repository refuses. The condition is on its output.
    probes = [step for step in steps if "git ls-remote" in str(step.get("run", ""))]
    assert len(probes) == 1 and probes[0].get("id"), "no step probes the anonymous read of the repository"
    assert f"steps.{probes[0]['id']}.outputs" in str(e16[0].get("if", "")), "E16 must wait for the probe"
    assert "GIT_TERMINAL_PROMPT" in str(probes[0].get("env", {})), "the probe must not wait for a login"
    assert "private repository" in str(probes[0]["run"]), "the log must say that the job skips a private repository"
    first_use = [index for index, step in enumerate(steps) if str(step.get("uses", "")).startswith("actions/checkout")]
    assert first_use and steps.index(probes[0]) < first_use[0], "the probe runs before any checkout, with no credential"


# Principle X and the pins, on every workflow of the render.


@pytest.mark.parametrize("target", sorted(ALL))
def test_no_workflow_but_the_plan_one_plans_applies_or_destroys(target: str) -> None:
    root = rendered(ALL[target])
    found = [
        f"{name}:{number}: {text.strip()}"
        for name in _workflows(root)
        if name != PLAN_WORKFLOW
        for number, text in _code_lines(root / WORKFLOWS / name)
        if PLAN_OR_APPLY.search(text)
    ]
    assert found == [], "\n".join(found[:SHOWN])


@pytest.mark.parametrize("target", sorted(ALL))
def test_no_workflow_but_the_plan_one_holds_a_cloud_identity_or_the_oidc_token(target: str) -> None:
    root = rendered(ALL[target])
    found = [
        f"{name}:{number}: {text.strip()}"
        for name in _workflows(root)
        if name != PLAN_WORKFLOW
        for number, text in _code_lines(root / WORKFLOWS / name)
        if CLOUD_IDENTITY.search(text) or OIDC.search(text) or OTHER_SECRET.search(text)
    ]
    assert found == [], "\n".join(found[:SHOWN])


@pytest.mark.parametrize("target", sorted(ALL))
def test_every_action_is_pinned_by_a_full_commit_sha(target: str) -> None:
    root = rendered(ALL[target])
    loose = []
    for name in _workflows(root):
        for number, text in _code_lines(root / WORKFLOWS / name):
            match = re.match(r"^[\s-]*uses:\s*(\S+)", text)
            if match is None or match.group(1).startswith("./"):
                continue
            if not PINNED.match(match.group(1).strip("\"'")):
                loose.append(f"{name}:{number}: {match.group(1)}")
    assert loose == [], "\n".join(loose[:SHOWN])


# The script of settings, run by the user.


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_render_holds_the_settings_script_and_the_ruleset(target: str) -> None:
    root = rendered(ALL[target])
    assert (root / SETTINGS_SCRIPT).is_file()
    assert (root / SETTINGS_SCRIPT).stat().st_mode & 0o111, "the script is not executable"
    assert (root / RULESET).is_file()


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_settings_script_is_valid_bash(target: str) -> None:
    script = rendered(ALL[target]) / SETTINGS_SCRIPT
    done = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_settings_script_passes_shellcheck(target: str) -> None:
    binary = shutil.which("shellcheck")
    if binary is None:
        pytest.skip("shellcheck is not on PATH here; the hook of pre-commit that runs it covers files of the repository only (E13-9)")
    script = rendered(ALL[target]) / SETTINGS_SCRIPT
    done = subprocess.run([binary, "-s", "bash", str(script)], capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stdout + done.stderr


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_settings_script_holds_no_token_and_uses_the_session_of_the_user(target: str) -> None:
    root = rendered(ALL[target])
    code = "\n".join(text for _, text in _code_lines(root / SETTINGS_SCRIPT))
    assert A_TOKEN.search(code) is None, A_TOKEN.search(code)
    assert "gh api" in code
    assert RULESET in code


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_settings_script_does_not_stay_silent_when_the_ruleset_is_refused(target: str) -> None:
    text = (rendered(ALL[target]) / SETTINGS_SCRIPT).read_text(encoding="utf-8")
    assert "require_code_owner_review" in text, "the script must say which setting is missing when GitHub refuses the ruleset"


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_readme_says_when_to_run_the_script(target: str) -> None:
    readme = (rendered(ALL[target]) / "README.md").read_text(encoding="utf-8")
    assert SETTINGS_SCRIPT in readme
    assert "administrat" in readme


def test_the_blueprint_page_lists_gcp_on_kind_and_the_settings_script() -> None:
    page = (rendered(BOTH) / "docs" / "blueprint.md").read_text(encoding="utf-8")
    assert "gcp-on-kind.yml" in page
    assert SETTINGS_SCRIPT in page
    only_local = (rendered(LOCAL) / "docs" / "blueprint.md").read_text(encoding="utf-8")
    assert "gcp-on-kind.yml" not in only_local


# The ruleset.


def _ruleset(root: Path) -> dict[str, Any]:
    loaded = json.loads((root / RULESET).read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def _rule(ruleset: dict[str, Any], kind: str) -> dict[str, Any]:
    (rule,) = [rule for rule in ruleset["rules"] if rule["type"] == kind]
    return dict(rule.get("parameters", {}))


def _required(root: Path) -> list[str]:
    checks = _rule(_ruleset(root), "required_status_checks")["required_status_checks"]
    return [check["context"] for check in checks]


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_ruleset_asks_for_the_review_of_the_code_owners(target: str) -> None:
    parameters = _rule(_ruleset(rendered(ALL[target])), "pull_request")
    assert parameters["require_code_owner_review"] is True
    assert parameters["allowed_merge_methods"] == ["squash"]


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_ruleset_requires_only_jobs_that_the_render_carries(target: str) -> None:
    root = rendered(ALL[target])
    required = _required(root)
    assert required, "a ruleset without a required check"
    assert len(required) == len(set(required))
    missing = sorted(set(required) - _job_names(root))
    assert missing == [], f"required checks that no job of the render carries: {missing}"


def test_the_required_checks_follow_the_targets_and_the_profile() -> None:
    """The two renders with `local` here are of the lite profile, which requires no e2e-standard (spec 003, D23).

    test_lite_profile.py checks that a render of the standard profile still requires it.
    """
    local_jobs = {"e2e-lite", "scan-images"}
    assert local_jobs <= set(_required(rendered(LOCAL)))
    assert local_jobs <= set(_required(rendered(BOTH)))
    assert "e2e-standard" not in set(_required(rendered(LOCAL))) | set(_required(rendered(BOTH)))
    assert not (local_jobs | {"e2e-standard"}) & set(_required(rendered(GCP)))


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_ruleset_does_not_require_a_job_that_may_skip_or_wait_on_a_person(target: str) -> None:
    required = set(_required(rendered(ALL[target])))
    assert not required & {"gcp-on-kind", "plan", "offline-standard"}


# SECU review of 2026-12-03 on the settings script and the ruleset (E13-3, E13-11).

GITHUB_ACTIONS_APP_ID = 15368
REFUSED_EXIT_CODE = 3

STUB_GH = """#!/usr/bin/env bash
case "$*" in
  "api repos/o/r/rulesets")
    if [ "${STUB_RULESETS:-refuse}" = "refuse" ]; then
      echo "HTTP 403: Upgrade to GitHub Pro" >&2
      exit 1
    fi
    echo "[]"
    ;;
  *) exit 0 ;;
esac
"""


def _run_settings(tmp_path: Path, script: Path, rulesets: str) -> subprocess.CompletedProcess[str]:
    """The script against a `gh` that answers 403 (`refuse`) or an empty list (`list`) for the rulesets."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    stub = bin_dir / "gh"
    stub.write_text(STUB_GH, encoding="utf-8")
    stub.chmod(0o755)
    jq = shutil.which("jq")
    if jq is None:
        pytest.skip("jq is not on PATH here: the script needs it")
    (bin_dir / "jq").symlink_to(jq)
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin", "STUB_RULESETS": rulesets, "HOME": str(tmp_path)}
    return subprocess.run(
        ["bash", str(script), "o/r"], capture_output=True, text=True, check=False, env=env, cwd=tmp_path
    )


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_settings_script_fails_when_github_refuses_the_rulesets(target: str, tmp_path: Path) -> None:
    """A user who chains the script in another script must not believe that the ruleset is in place."""
    script = rendered(ALL[target]) / SETTINGS_SCRIPT
    done = _run_settings(tmp_path, script, "refuse")
    assert done.returncode == REFUSED_EXIT_CODE, done.stdout + done.stderr
    assert "Ruleset NOT applied" in done.stderr


def test_the_settings_script_succeeds_when_the_ruleset_is_posted(tmp_path: Path) -> None:
    script = rendered(BOTH) / SETTINGS_SCRIPT
    done = _run_settings(tmp_path, script, "list")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Ruleset main created." in done.stdout


@pytest.mark.parametrize("target", sorted(ALL))
def test_every_required_check_comes_from_the_github_actions_app(target: str) -> None:
    """Without an integration_id, another app could post a status with the same name."""
    checks = _rule(_ruleset(rendered(ALL[target])), "required_status_checks")["required_status_checks"]
    wrong = [check["context"] for check in checks if check.get("integration_id") != GITHUB_ACTIONS_APP_ID]
    assert wrong == [], f"checks without integration_id {GITHUB_ACTIONS_APP_ID}: {wrong}"


@pytest.mark.parametrize("target", sorted(ALL))
def test_the_readme_does_not_claim_what_github_does_not_document(target: str) -> None:
    """E13-11: the owner review at zero approvals, and the approvals that a workflow may give."""
    readme = (rendered(ALL[target]) / "README.md").read_text(encoding="utf-8")
    assert "zéro approbation" in readme
    assert "can_approve_pull_request_reviews" in readme
